"""Settings, vehicles, crew, papers, maintenance and safety events (stories 1, 5 and 6)."""

from datetime import date, datetime, time, timedelta
from typing import Any
from uuid import UUID, uuid7
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from erp.adapters import email, malware, pictures, storage
from erp.adapters.tracking import providers
from erp.core import clock, jobs, paging
from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context, unattended_context
from erp.modules.academics import public as academics
from erp.modules.access import public as access
from erp.modules.fees import public as fees
from erp.modules.hr import public as hr
from erp.modules.identity import public as identity
from erp.modules.transport import planning, reach
from erp.modules.transport import schemas as s
from erp.modules.transport.models import (
    Crew,
    Maintenance,
    Paper,
    Route,
    SafetyEvent,
    Settings,
    Vehicle,
)

PAPERS_KIND = "transport_papers"
MAX_BYTES = 5 * 1024 * 1024


def _shown_settings(row: Settings) -> dict[str, Any]:
    names = ("enabled", "fee_head_id", "one_way_percent", "warning_days", "provider", "key_id")
    return {
        **{n: getattr(row, n) for n in names},
        "providers": sorted(providers.available()),
        "version": row.version,
    }


def get_settings(ctx: Context, school_id: UUID) -> dict[str, Any]:
    return _shown_settings(reach.whole_school(ctx, school_id, reach.MANAGE, on=False))


def save_settings(ctx: Context, school_id: UUID, body: s.TransportSettingsSave) -> dict[str, Any]:
    row = reach.whole_school(ctx, school_id, reach.MANAGE, on=False)
    if row.version != body.version:
        raise conflict("changed")
    account = (body.provider, body.key_id)
    if body.secret or account != (row.provider, row.key_id):
        ctx.require_confirmation()
    if body.provider is not None:
        if body.provider not in providers.available():
            raise invalid("provider", "unknown")
        if not body.key_id:
            raise invalid("key_id", "required")
        if not body.secret and (row.secret is None or body.provider != row.provider):
            raise invalid("secret", "required")
    if body.fee_head_id != row.fee_head_id:
        fees.transport.use_head(ctx, school_id, body.fee_head_id)
    first = row.version == 0
    row.enabled, row.fee_head_id = body.enabled, body.fee_head_id
    row.one_way_percent, row.warning_days = body.one_way_percent, body.warning_days
    row.provider = body.provider
    row.key_id = body.key_id if body.provider else None
    if body.secret and body.provider:
        row.secret = identity.cipher().encrypt(body.secret.encode())
    elif body.provider is None:
        row.secret = None
    if first:
        row.version = 1
        ctx.db.add(row)
        _plan_papers(ctx.db, ctx.organization.time_zone, school_id, clock.now())
    else:
        row.version += 1
    ctx.db.flush()
    reach.record(
        ctx,
        "transport_settings.updated",
        school_id,
        enabled=row.enabled,
        one_way_percent=row.one_way_percent,
        warning_days=row.warning_days,
        provider=row.provider,
    )
    return _shown_settings(row)


def _due_counts(ctx: Context, school_id: UUID, column: Any) -> dict[UUID, int]:
    """Papers ended or ending within the warning period, for each vehicle or crew member."""
    limit = academics.today(ctx) + timedelta(days=reach.settings(ctx, school_id).warning_days)
    query = (
        select(column, func.count())
        .where(Paper.school_id == school_id, column.is_not(None), Paper.ends_on <= limit)
        .where(reach.latest())
        .group_by(column)
    )
    return {owner: int(n) for owner, n in ctx.db.execute(query)}


def _vehicle(row: Vehicle, due: dict[UUID, int]) -> dict[str, Any]:
    names = ("id", "campus_id", "registration", "seats", "hired", "contractor", "off_road")
    return {
        **{n: getattr(row, n) for n in names},
        "checks": row.checks,
        "version": row.version,
        "papers_due": due.get(row.id, 0),
    }


def vehicles(ctx: Context, school_id: UUID) -> dict[str, Any]:
    places = reach.school(ctx, school_id, reach.VIEW)
    due = _due_counts(ctx, school_id, Paper.vehicle_id)
    query = select(Vehicle).where(Vehicle.school_id == school_id, Vehicle.campus_id.in_(places))
    rows = ctx.db.scalars(query.order_by(Vehicle.registration))
    return {"items": [_vehicle(v, due) for v in rows]}


def save_vehicle(
    ctx: Context, school_id: UUID | None, vehicle_id: UUID | None, body: s.VehicleWrite
) -> dict[str, Any]:
    if vehicle_id:
        row = reach.vehicle(ctx, vehicle_id, lock=True)
        school_id = row.school_id
        if row.version != body.version:
            raise conflict("changed")
    else:
        assert school_id is not None  # noqa: S101  one of the two is given
        row = Vehicle(
            id=uuid7(), organization_id=ctx.organization.id, school_id=school_id, version=0
        )
    reach.place(ctx, school_id, body.campus_id, reach.MANAGE)
    if vehicle_id and body.campus_id != row.campus_id:
        used = select(Route.id).where(Route.vehicle_id == row.id).limit(1)
        if ctx.db.scalar(used):
            raise conflict("in_use")
    if vehicle_id and body.seats < row.seats and planning.most_riders(ctx, row.id) > body.seats:
        raise conflict("no_seat")
    for name in ("campus_id", "registration", "seats", "hired", "off_road"):
        setattr(row, name, getattr(body, name))
    row.contractor = body.contractor if body.hired else None
    row.checks = sorted(set(body.checks))
    row.version += 1
    try:
        with ctx.db.begin_nested():
            ctx.db.add(row)
            ctx.db.flush()
    except IntegrityError as taken:
        raise invalid("registration", "taken") from taken
    reach.record(
        ctx,
        "transport_vehicle.saved",
        school_id,
        row.campus_id,
        registration=row.registration,
        seats=row.seats,
        off_road=row.off_road,
    )
    return _vehicle(row, _due_counts(ctx, school_id, Paper.vehicle_id))


def _crew(row: Crew, due: dict[UUID, int]) -> dict[str, Any]:
    return {
        "id": row.id,
        "campus_id": row.campus_id,
        "kind": row.kind,
        "staff_id": row.staff_id,
        "full_name": None if row.staff_id else row.name,
        "name": row.name,
        "user_id": row.user_id,
        "licence_number": None,
        "status": row.status,
        "papers_due": due.get(row.id, 0),
        "version": row.version,
    }


def crew_list(ctx: Context, school_id: UUID) -> dict[str, Any]:
    places = reach.school(ctx, school_id, reach.VIEW)
    due = _due_counts(ctx, school_id, Paper.crew_id)
    query = select(Crew).where(Crew.school_id == school_id, Crew.campus_id.in_(places))
    return {"items": [_crew(c, due) for c in ctx.db.scalars(query.order_by(Crew.name))]}


def _accounts(ctx: Context, school_id: UUID) -> dict[UUID, str]:
    """Accounts with a role at the school, which a crew member may sign in with."""
    users = identity.get_users(ctx.db, access.members(ctx.db, school_id, None))
    return {i: u.full_name for i, u in users.items() if u.status != "deactivated"}


def crew_choices(ctx: Context, school_id: UUID) -> dict[str, Any]:
    places = reach.school(ctx, school_id, reach.MANAGE)
    accounts = _accounts(ctx, school_id)
    return {
        "staff": [
            {"staff_id": m.staff_id, "name": m.name, "user_id": m.user_id}
            for m in hr.working(ctx, school_id, places)
        ],
        "accounts": [
            {"user_id": i, "name": n}
            for i, n in sorted(accounts.items(), key=lambda pair: pair[1].casefold())
        ],
    }


def save_crew(
    ctx: Context, school_id: UUID | None, crew_id: UUID | None, body: s.CrewWrite
) -> dict[str, Any]:
    if crew_id:
        row = reach.crew(ctx, crew_id, lock=True)
        school_id = row.school_id
        if row.version != body.version:
            raise conflict("changed")
    else:
        assert school_id is not None  # noqa: S101  one of the two is given
        row = Crew(id=uuid7(), organization_id=ctx.organization.id, school_id=school_id, version=0)
    reach.place(ctx, school_id, body.campus_id, reach.MANAGE)
    if (
        body.user_id
        and body.user_id != row.user_id
        and body.user_id not in _accounts(ctx, school_id)
    ):
        raise invalid("user_id", "unknown")
    if body.staff_id:
        members = reach.campuses(ctx, school_id, reach.MANAGE)
        found = {m.staff_id: m for m in hr.working(ctx, school_id, members)}
        if body.staff_id not in found and body.staff_id != row.staff_id:
            raise invalid("staff_id", "unknown")
        name = found[body.staff_id].name if body.staff_id in found else row.name
    elif body.full_name:
        name = body.full_name
    else:
        raise invalid("full_name", "required")
    row.campus_id, row.kind, row.staff_id = body.campus_id, body.kind, body.staff_id
    row.name, row.user_id, row.status = name, body.user_id, body.status
    if body.licence_number:
        row.licence_number = identity.cipher().encrypt(body.licence_number.encode())
    row.version += 1
    ctx.db.add(row)
    ctx.db.flush()
    reach.record(
        ctx,
        "transport_crew.saved",
        school_id,
        row.campus_id,
        name=row.name,
        kind=row.kind,
        status=row.status,
    )
    return _crew(row, _due_counts(ctx, school_id, Paper.crew_id))


def licence(ctx: Context, crew_id: UUID) -> dict[str, Any]:
    row = reach.crew(ctx, crew_id)
    ctx.require_confirmation()
    reach.record(ctx, "transport_licence.viewed", row.school_id, row.campus_id, name=row.name)
    found = row.licence_number
    return {"licence_number": identity.cipher().decrypt(found).decode() if found else None}


# Papers


def _owners(ctx: Context, school_id: UUID, places: list[UUID]) -> dict[UUID, str]:
    vehicles_ = select(Vehicle.id, Vehicle.registration).where(
        Vehicle.school_id == school_id, Vehicle.campus_id.in_(places)
    )
    crew_ = select(Crew.id, Crew.name).where(
        Crew.school_id == school_id, Crew.campus_id.in_(places)
    )
    found = {i: name for i, name in ctx.db.execute(vehicles_)}
    return found | {i: name for i, name in ctx.db.execute(crew_)}


def _paper(row: Paper, owner: str) -> dict[str, Any]:
    names = ("id", "vehicle_id", "crew_id", "kind", "number", "ends_on")
    return {**{n: getattr(row, n) for n in names}, "has_file": bool(row.file_key), "owner": owner}


def papers(ctx: Context, school_id: UUID, due: bool) -> dict[str, Any]:
    places = reach.school(ctx, school_id, reach.VIEW)
    owners = _owners(ctx, school_id, places)
    query = select(Paper).where(Paper.school_id == school_id, reach.latest())
    if due:
        limit = academics.today(ctx) + timedelta(days=reach.settings(ctx, school_id).warning_days)
        query = query.where(Paper.ends_on <= limit)
    rows = ctx.db.scalars(query.order_by(Paper.ends_on, Paper.id))
    return {
        "items": [
            _paper(p, owners[owner])
            for p in rows
            if (owner := p.vehicle_id or p.crew_id) is not None and owner in owners
        ]
    }


def add_paper(ctx: Context, school_id: UUID, body: s.PaperWrite) -> dict[str, Any]:
    places = reach.school(ctx, school_id, reach.MANAGE)
    if (body.vehicle_id is None) == (body.crew_id is None):
        raise invalid("vehicle_id", "required")
    owners = _owners(ctx, school_id, places)
    owner = body.vehicle_id or body.crew_id
    assert owner is not None  # noqa: S101  checked above
    if owner not in owners:
        raise invalid("vehicle_id" if body.vehicle_id else "crew_id", "unknown")
    row = Paper(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=school_id,
        **body.model_dump(),
    )
    ctx.db.add(row)
    ctx.db.flush()
    reach.record(
        ctx, "transport_paper.saved", school_id, kind=row.kind, ends_on=row.ends_on.isoformat()
    )
    return _paper(row, owners[owner])


def _find_paper(ctx: Context, paper_id: UUID) -> tuple[Paper, str]:
    row = ctx.db.get(Paper, paper_id)
    if row is None:
        raise not_found()
    places = reach.school(ctx, row.school_id, reach.MANAGE)
    owners = _owners(ctx, row.school_id, places)
    owner = row.vehicle_id or row.crew_id
    if owner is None or owner not in owners:
        raise not_found()
    return row, owners[owner]


def attach(ctx: Context, paper_id: UUID, data: bytes) -> dict[str, Any]:
    row, owner = _find_paper(ctx, paper_id)
    if len(data) > MAX_BYTES:
        raise invalid("file", "too_large")
    malware.scan(data)
    if data.startswith(b"%PDF-"):
        row.media_type, extension = "application/pdf", "pdf"
    else:
        data, row.media_type, extension = pictures.redraw(data, 3000, "JPEG"), "image/jpeg", "jpg"
    row.file_key = storage.save(ctx.organization.id, "transport", extension, data)
    ctx.db.flush()
    reach.record(
        ctx, "transport_paper.saved", row.school_id, kind=row.kind,
        ends_on=row.ends_on.isoformat(),
    )  # fmt: skip
    return _paper(row, owner)


def download(ctx: Context, paper_id: UUID) -> tuple[bytes, str, str]:
    row, _ = _find_paper(ctx, paper_id)
    if not row.file_key:
        raise not_found()
    data = storage.read(ctx.organization.id, row.file_key)
    return data, str(row.media_type), f"paper.{row.file_key.rsplit('.', 1)[1]}"


def _plan_papers(db: Session, zone: str, school_id: UUID, after: datetime) -> None:
    """Every morning at nine, by the organization's clock."""
    local = after.astimezone(ZoneInfo(zone))
    when = datetime.combine(local.date(), time(9), local.tzinfo)
    if when <= local:
        when += timedelta(days=1)
    day = when.date().isoformat()
    jobs.enqueue(
        db,
        PAPERS_KIND,
        {"school_id": str(school_id), "day": day},
        key=f"{PAPERS_KIND}:{school_id}:{day}",
        after=when,
    )


@jobs.handler(PAPERS_KIND)
def warn_papers(db: Session, payload: dict[str, Any]) -> None:
    """Once when a paper comes into the warning period, and once when it ends (research R9)."""
    ctx = unattended_context(db, "transport.papers", "Transport")
    school_id, today = UUID(payload["school_id"]), date.fromisoformat(payload["day"])
    settings = reach.settings(ctx, school_id)
    if not settings.enabled:
        return
    limit = today + timedelta(days=settings.warning_days)
    query = select(Paper).where(
        Paper.school_id == school_id, Paper.ends_on <= limit, reach.latest()
    )
    new = []
    for row in db.scalars(query):
        if row.ends_on < today and not row.warned_ended:
            row.warned_ended = row.warned_soon = True
            new.append(row)
        elif row.ends_on >= today and not row.warned_soon:
            row.warned_soon = True
            new.append(row)
    _plan_papers(db, ctx.organization.time_zone, school_id, clock.now())
    if not new:
        return
    managers = [
        user
        for user in access.members(db, school_id, None)
        if access.load_grants(db, user).holds_in_school(reach.MANAGE, school_id)
    ]
    for user in identity.get_users(db, set(managers)).values():
        if user.email and user.status == "active":
            email.send(
                user.email,
                "transport_papers",
                user.language or "en",
                ctx.organization.slug,
                count=str(len(new)),
            )


# Maintenance and safety events


def _work(row: Maintenance) -> dict[str, Any]:
    names = ("id", "vehicle_id", "on", "kind", "what", "cost", "next_due_on")
    return {n: getattr(row, n) for n in names}


def maintenance(ctx: Context, vehicle_id: UUID) -> dict[str, Any]:
    reach.vehicle(ctx, vehicle_id, reach.VIEW)
    query = select(Maintenance).where(Maintenance.vehicle_id == vehicle_id)
    rows = ctx.db.scalars(query.order_by(Maintenance.on.desc(), Maintenance.id.desc()))
    return {"items": [_work(m) for m in rows]}


def add_maintenance(ctx: Context, vehicle_id: UUID, body: s.MaintenanceWrite) -> dict[str, Any]:
    vehicle = reach.vehicle(ctx, vehicle_id)
    row = Maintenance(
        id=uuid7(),
        organization_id=ctx.organization.id,
        vehicle_id=vehicle_id,
        by=ctx.user.id,
        **body.model_dump(),
    )
    ctx.db.add(row)
    ctx.db.flush()
    reach.record(
        ctx,
        "transport_maintenance.recorded",
        vehicle.school_id,
        vehicle.campus_id,
        kind=row.kind,
        cost=row.cost,
    )
    return _work(row)


def _event(row: SafetyEvent, names: dict[UUID, str]) -> dict[str, Any]:
    fields = ("id", "vehicle_id", "route_id", "at", "kind", "what", "action", "told")
    return {**{n: getattr(row, n) for n in fields}, "by": names.get(row.by, "")}


def events(ctx: Context, school_id: UUID, cursor: str | None) -> dict[str, Any]:
    places = reach.school(ctx, school_id, reach.VIEW)
    query = select(SafetyEvent).where(
        SafetyEvent.school_id == school_id,
        SafetyEvent.campus_id.is_(None) | SafetyEvent.campus_id.in_(places),
    )
    rows, following = paging.page(ctx.db, query, SafetyEvent.id, cursor, 50)
    users = identity.get_users(ctx.db, {r.by for r in rows})
    names = {i: u.full_name for i, u in users.items()}
    return {"items": [_event(r, names) for r in rows], "next_cursor": following}


def add_event(ctx: Context, school_id: UUID, body: s.SafetyEventWrite) -> dict[str, Any]:
    places = reach.school(ctx, school_id, reach.MANAGE)
    campus_id = None
    items: tuple[tuple[str, type[Vehicle] | type[Route], UUID | None], ...] = (
        ("vehicle_id", Vehicle, body.vehicle_id),
        ("route_id", Route, body.route_id),
    )
    for field, model, item_id in items:
        if item_id is None:
            continue
        query = select(model.campus_id).where(model.id == item_id, model.school_id == school_id)
        campus_id = ctx.db.scalar(query)
        if campus_id not in places:
            raise invalid(field, "unknown")
    if body.at > clock.now() + timedelta(minutes=5):
        raise invalid("at", "in_future")
    row = SafetyEvent(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=school_id,
        campus_id=campus_id,
        by=ctx.user.id,
        **body.model_dump(),
    )
    ctx.db.add(row)
    ctx.db.flush()
    reach.record(ctx, "transport_event.recorded", school_id, campus_id, kind=row.kind)
    return _event(row, {ctx.user.id: ctx.user.full_name})
