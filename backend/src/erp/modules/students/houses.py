"""Houses of a school (FR-032)."""

from collections import Counter
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import func, or_, select

from erp.core.errors import conflict, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.access import public as access
from erp.modules.audit.public import Event, changes
from erp.modules.students import places, rules, settings, visibility
from erp.modules.students import schemas as s
from erp.modules.students.models import Admission, House


def _counts(ctx: Context, school_id: UUID) -> dict[UUID, int]:
    now = academics.today(ctx)
    rows = ctx.db.execute(
        select(Admission.house_id, func.count())
        .where(
            Admission.school_id == school_id,
            Admission.house_id.is_not(None),
            Admission.latest,
            or_(Admission.last_day.is_(None), Admission.last_day >= now),
        )
        .group_by(Admission.house_id)
    )
    return {house_id: number for house_id, number in rows if house_id}


def _described(row: House, counts: dict[UUID, int] | None) -> dict[str, Any]:
    fields = ("id", "school_id", "name", "status", "version")
    students = None if counts is None else counts.get(row.id, 0)
    return {**{f: getattr(row, f) for f in fields}, "students": students}


def _may_count(ctx: Context, school_id: UUID) -> bool:
    return ctx.grants.allows("student.view_all", access.school(school_id))


def listing(ctx: Context, school_id: UUID) -> Any:
    settings.view_school(ctx, school_id, "student.view")
    counts = _counts(ctx, school_id) if _may_count(ctx, school_id) else None
    query = select(House).where(House.school_id == school_id).order_by(House.name)
    return [_described(row, counts) for row in ctx.db.scalars(query)]


def _record(ctx: Context, action: str, row: House, old: Any = None, new: Any = None) -> None:
    ctx.record(
        Event(f"house.{action}", "success", "house", row.id, row.school_id, old=old, new=new)
    )


def add(ctx: Context, school_id: UUID, body: s.HouseCreate) -> Any:
    settings.require_school(ctx, school_id, "student.settings")
    row = House(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=school_id,
        name=body.name,
        status="active",
        version=1,
    )
    ctx.db.add(row)
    ctx.db.flush()
    _record(ctx, "created", row, new={"name": row.name, "status": row.status})
    return _described(row, {})


def _find(ctx: Context, house_id: UUID) -> House:
    query = select(House).where(House.id == house_id).with_for_update()
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    settings.require_school(ctx, row.school_id, "student.settings")
    return row


def update(ctx: Context, house_id: UUID, body: s.HouseUpdate) -> Any:
    row = _find(ctx, house_id)
    if row.version != body.version:
        raise conflict("changed")
    before = {"name": row.name, "status": row.status}
    for key, value in s.given(body).items():
        setattr(row, key, value)
    row.version += 1
    ctx.db.flush()
    old, new = changes(before, {"name": row.name, "status": row.status})
    if new:
        _record(ctx, "updated", row, old, new)
    return _described(row, _counts(ctx, row.school_id))


def remove(ctx: Context, house_id: UUID) -> None:
    row = _find(ctx, house_id)
    ctx.db.delete(row)
    ctx.db.flush()  # refused by the database while a student belongs to it
    _record(ctx, "deleted", row, old={"name": row.name, "status": row.status})


def share_out(ctx: Context, section_id: UUID, body: s.HouseShare) -> Any:
    """Share the students of a section equally between the active houses."""
    section = academics.change_section(ctx, section_id, "student.manage")
    day = min(max(academics.today(ctx), section.year.starts_on), section.year.ends_on)
    present = places.on_day(ctx, section, day)
    seen = sorted(
        visibility.many(ctx, present.keys()).values(), key=lambda x: rules.search_form(x.name)
    )
    seen = [x for x in seen if x.latest]
    query = select(House).where(House.school_id == section.school_id, House.status == "active")
    houses = {h.id: h for h in ctx.db.scalars(query.order_by(House.name))}
    if not houses:
        raise conflict("status_conflict")
    kept = [x for x in seen if body.keep_existing and x.admission.house_id in houses]
    counts = {i: sum(x.admission.house_id == i for x in kept) for i in houses}
    shared = rules.share_out([x.student.id for x in seen if x not in kept], counts)
    for x in seen:
        house_id = shared.get(x.student.id)
        if house_id and x.admission.house_id != house_id:
            x.admission.house_id = house_id
            x.admission.version += 1
    ctx.db.flush()
    total = Counter(x.admission.house_id for x in seen)
    ctx.record(
        Event(
            "house.shared_out",
            "success",
            "section",
            section.id,
            section.school_id,
            section.campus_id,
            new={
                "year": section.year.name,
                "class": section.class_name,
                "section": section.name,
                "students": len(shared),
            },
        )
    )
    if body.preview:
        ctx.db.rollback()
    return {
        "saved": not body.preview,
        "houses": [
            {"house_id": i, "name": h.name, "students": total[i]} for i, h in houses.items()
        ],
    }
