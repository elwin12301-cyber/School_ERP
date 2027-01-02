"""Settings, the privacy notice, rounds and their classes (Story 1)."""

from collections.abc import Collection
from typing import Any
from uuid import UUID

from sqlalchemy import delete, func, select

from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.admissions import reach
from erp.modules.admissions import schemas as s
from erp.modules.admissions.models import (
    AdmissionNotice,
    AdmissionRound,
    Application,
    Draw,
    RoundClass,
    SelectionStep,
)
from erp.modules.audit.public import Event, changes

SETTINGS = ("enabled", "enquiry_form", "offer_days", "keep_months", "number_prefix")
ROUND = ("name", "opens_on", "closes_on", "status")
CLASS = (
    "seats",
    "reference_date",
    "min_age_months",
    "max_age_months",
    "previous_class",
    "documents",
    "application_fee",
    "application_fee_name",
    "application_fee_required",
    "admission_fee",
    "admission_fee_name",
    "young",
    "steps_on",
)
# From each status, what it may become. A round that was opened is never a draft again.
NEXT = {"draft": {"open"}, "open": {"closed"}, "closed": {"open"}}


def check_version(row: Any, version: int) -> None:
    if row.version != version:
        raise conflict("changed")
    row.version += 1


# Settings and notice


def view_settings(ctx: Context, school_id: UUID) -> Any:
    reach.view_school(ctx, school_id)
    return reach.settings(ctx, school_id)


def save_settings(ctx: Context, school_id: UUID, body: s.SettingsSave) -> Any:
    reach.change_school(ctx, school_id, "admission.setup")
    reach.lock(ctx, school_id)
    row = reach.settings(ctx, school_id)
    before = {f: getattr(row, f) for f in SETTINGS}
    check_version(row, body.version)
    for key, value in s.given(body).items():
        setattr(row, key, value)
    ctx.db.add(row)
    ctx.db.flush()
    old, new = changes(before, {f: getattr(row, f) for f in SETTINGS})
    if new:
        ctx.record(
            Event(
                "admission_settings.updated", "success", "school", school_id, school_id,
                old=old, new=new,
            )
        )  # fmt: skip
    return row


def latest_notice(ctx: Context, school_id: UUID) -> AdmissionNotice | None:
    query = (
        select(AdmissionNotice)
        .where(AdmissionNotice.school_id == school_id)
        .order_by(AdmissionNotice.number.desc())
        .limit(1)
    )
    return ctx.db.scalars(query).one_or_none()


def _notice_out(row: AdmissionNotice | None) -> s.Notice:
    if row is None:
        return s.Notice(number=0, text="", written_at=None)
    return s.Notice(number=row.number, text=row.text, written_at=row.at)


def view_notice(ctx: Context, school_id: UUID) -> s.Notice:
    reach.view(ctx, school_id)
    return _notice_out(latest_notice(ctx, school_id))


def save_notice(ctx: Context, school_id: UUID, body: s.NoticeSave) -> s.Notice:
    """A new version. Applications keep pointing at the text their family read."""
    reach.view(ctx, school_id)
    reach.change_school(ctx, school_id, "admission.setup")
    reach.lock(ctx, school_id)
    latest = latest_notice(ctx, school_id)
    if body.number != (latest.number if latest else 0):
        raise conflict("changed")
    row = AdmissionNotice(
        organization_id=ctx.organization.id,
        school_id=school_id,
        number=body.number + 1,
        text=body.text,
        written_by=ctx.user.id,
    )
    ctx.db.add(row)
    ctx.db.flush()
    ctx.db.refresh(row)
    new = {"number": row.number}
    ctx.record(
        Event("admission_notice.written", "success", "school", school_id, school_id, new=new)
    )
    return _notice_out(row)


# Rounds


def _class_out(row: RoundClass, names: dict[UUID, str]) -> dict[str, Any]:
    values = {f: getattr(row, f) for f in CLASS}
    return {
        **values,
        "id": row.id,
        "class_id": row.class_id,
        "class_name": names.get(row.class_id, ""),
        "version": row.version,
    }


def _out(ctx: Context, school_id: UUID, rounds: Collection[AdmissionRound]) -> list[dict[str, Any]]:
    names = academics.class_names(ctx, school_id)
    order = {id_: place for place, id_ in enumerate(names)}
    query = select(RoundClass).where(RoundClass.round_id.in_([r.id for r in rounds]))
    offered = sorted(ctx.db.scalars(query), key=lambda c: order.get(c.class_id, 0))
    fields = ("id", "school_id", "campus_id", "year_id", *ROUND, "version")
    return [
        {
            **{f: getattr(r, f) for f in fields},
            "classes": [_class_out(c, names) for c in offered if c.round_id == r.id],
        }
        for r in rounds
    ]


def list_rounds(ctx: Context, school_id: UUID) -> list[dict[str, Any]]:
    reach.view(ctx, school_id)
    query = (
        select(AdmissionRound)
        .where(AdmissionRound.school_id == school_id)
        .order_by(AdmissionRound.opens_on.desc(), AdmissionRound.name)
    )
    seen = [
        r
        for r in ctx.db.scalars(query)
        if reach.sees_campus(ctx, "admission.view", school_id, r.campus_id)
    ]
    return _out(ctx, school_id, seen)


def _record(ctx: Context, action: str, row: AdmissionRound, old: Any, new: Any) -> None:
    ctx.record(
        Event(
            action, "success", "admission_round", row.id, row.school_id, row.campus_id,
            old=old, new=new,
        )
    )  # fmt: skip


def create_round(ctx: Context, school_id: UUID, body: s.RoundCreate) -> dict[str, Any]:
    reach.view(ctx, school_id)
    if ctx.grants.hierarchy.campus_schools.get(body.campus_id) != school_id:
        raise invalid("campus_id", "unknown")
    reach.change_campus(ctx, school_id, body.campus_id, "admission.setup")
    year = academics.find_year(ctx, body.year_id)
    if year.school_id != school_id:
        raise invalid("year_id", "unknown")
    if year.status == "closed":
        raise conflict("year_closed")
    if body.closes_on < body.opens_on:
        raise invalid("closes_on", "before_start")
    reach.lock(ctx, school_id)
    row = AdmissionRound(organization_id=ctx.organization.id, school_id=school_id, **dict(body))
    ctx.db.add(row)
    ctx.db.flush()
    _record(ctx, "admission_round.created", row, None, {f: getattr(row, f) for f in ROUND})
    return _out(ctx, school_id, [row])[0]


def _find_round(ctx: Context, round_id: UUID) -> AdmissionRound:
    query = select(AdmissionRound).where(AdmissionRound.id == round_id)
    row = ctx.db.scalars(query).one_or_none()
    if row is None or not reach.sees_campus(ctx, "admission.view", row.school_id, row.campus_id):
        raise not_found()
    return row


def _change_round(ctx: Context, round_id: UUID) -> AdmissionRound:
    """The round, locked for a change by someone who may set it up."""
    found = _find_round(ctx, round_id)
    reach.view(ctx, found.school_id)
    reach.change_campus(ctx, found.school_id, found.campus_id, "admission.setup")
    reach.lock(ctx, found.school_id)
    return _find_round(ctx, round_id)


def _classes(ctx: Context, round_id: UUID) -> list[RoundClass]:
    return list(ctx.db.scalars(select(RoundClass).where(RoundClass.round_id == round_id)))


def update_round(ctx: Context, round_id: UUID, body: s.RoundUpdate) -> dict[str, Any]:
    row = _change_round(ctx, round_id)
    before = {f: getattr(row, f) for f in ROUND}
    check_version(row, body.version)
    values = s.given(body)
    status = values.get("status", row.status)
    if status != row.status:
        if status not in NEXT[row.status]:
            raise conflict("status_conflict")
        if status == "open":
            if latest_notice(ctx, row.school_id) is None:
                raise conflict("notice_missing")
            if not any(c.seats > 0 for c in _classes(ctx, row.id)):
                raise invalid("status", "no_classes")
    for key, value in values.items():
        setattr(row, key, value)
    if row.closes_on < row.opens_on:
        raise invalid("closes_on", "before_start")
    ctx.db.flush()
    old, new = changes(before, {f: getattr(row, f) for f in ROUND})
    if new:
        _record(ctx, "admission_round.updated", row, old, new)
    return _out(ctx, row.school_id, [row])[0]


def _applications(ctx: Context, class_ids: Collection[UUID]) -> int:
    query = select(func.count(Application.id)).where(Application.round_class_id.in_(class_ids))
    return ctx.db.scalar(query) or 0


def delete_round(ctx: Context, round_id: UUID) -> None:
    row = _change_round(ctx, round_id)
    ids = [c.id for c in _classes(ctx, row.id)]
    if _applications(ctx, ids):
        raise conflict("in_use")
    old = {f: getattr(row, f) for f in ROUND}
    _record(ctx, "admission_round.deleted", row, old, None)
    ctx.db.execute(delete(SelectionStep).where(SelectionStep.round_class_id.in_(ids)))
    ctx.db.execute(delete(RoundClass).where(RoundClass.round_id == row.id))
    ctx.db.delete(row)
    ctx.db.flush()


def _used(ctx: Context, round_class_id: UUID) -> bool:
    """Whether anyone applied to the class, or a test, interview or draw was planned for it."""
    for model in (Application, SelectionStep, Draw):
        query = select(model.id).where(model.round_class_id == round_class_id).limit(1)
        if ctx.db.scalars(query).first():
            return True
    return False


def _check_class(body: s.RoundClassSave) -> None:
    if body.young and body.steps_on:
        raise conflict("screening_forbidden")
    low, high = body.min_age_months, body.max_age_months
    if (low is not None or high is not None) and body.reference_date is None:
        raise invalid("reference_date", "required")
    if low is not None and high is not None and low > high:
        raise invalid("max_age_months", "before_start")
    for fee, name in (
        ("application_fee", body.application_fee_name),
        ("admission_fee", body.admission_fee_name),
    ):
        if getattr(body, fee) is not None and name is None:
            raise invalid(f"{fee}_name", "required")
    if body.application_fee_required and body.application_fee is None:
        raise invalid("application_fee", "required")


def save_class(ctx: Context, round_id: UUID, body: s.RoundClassSave) -> dict[str, Any]:
    """Add a class to a round, or change what it asks. Decisions already made stay."""
    round_ = _change_round(ctx, round_id)
    _check_class(body)
    names = academics.class_names(ctx, round_.school_id, active=True)
    existing = [c for c in _classes(ctx, round_.id) if c.class_id == body.class_id]
    values = {**body.model_dump(include=set(CLASS)), "documents": sorted(set(body.documents))}
    if existing:
        row, action = existing[0], "admission_class.updated"
        before = {f: getattr(row, f) for f in CLASS}
        check_version(row, body.version)
        if body.young != row.young:
            if _used(ctx, row.id):
                raise conflict("in_use")
            row.young_confirmed_by = ctx.user.id
        for key, value in values.items():
            setattr(row, key, value)
    else:
        if body.version != 0:
            raise conflict("changed")
        if body.class_id not in names:
            raise invalid("class_id", "unknown")
        action, before = "admission_class.added", dict.fromkeys(CLASS)
        row = RoundClass(
            organization_id=ctx.organization.id,
            school_id=round_.school_id,
            round_id=round_.id,
            class_id=body.class_id,
            young_confirmed_by=ctx.user.id,
            **values,
        )
        ctx.db.add(row)
    ctx.db.flush()
    names = academics.class_names(ctx, round_.school_id)
    old, new = changes(before, {f: getattr(row, f) for f in CLASS})
    if new:
        shown = {"class": names.get(row.class_id), "seats": row.seats, "steps_on": row.steps_on}
        fees = {"application": row.application_fee, "admission": row.admission_fee}
        _record(ctx, action, round_, old, {**shown, "fees": fees})
    return _class_out(row, names)


def remove_class(ctx: Context, round_class_id: UUID) -> None:
    query = select(RoundClass).where(RoundClass.id == round_class_id)
    found = ctx.db.scalars(query).one_or_none()
    if found is None:
        raise not_found()
    round_ = _change_round(ctx, found.round_id)
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    if _used(ctx, row.id):
        raise conflict("in_use")
    if round_.status == "open" and not any(
        c.seats > 0 for c in _classes(ctx, round_.id) if c.id != row.id
    ):
        raise conflict("status_conflict")
    name = academics.class_names(ctx, round_.school_id).get(row.class_id)
    _record(ctx, "admission_class.removed", round_, {"class": name, "seats": row.seats}, None)
    ctx.db.delete(row)
    ctx.db.flush()
