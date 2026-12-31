"""The day at a campus: counts, unmarked sections and absences (Story 3)."""

from collections import Counter
from datetime import date
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import select

from erp.core import clock
from erp.core.errors import conflict, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import SectionInfo
from erp.modules.access import public as access
from erp.modules.attendance import reach, registers
from erp.modules.attendance import schemas as s
from erp.modules.attendance.models import AbsenceContact, Mark, Register
from erp.modules.identity import public as identity
from erp.modules.students import public as students

STATUSES = ("present", "absent", "late", "half_day", "leave")


def _sections(ctx: Context, campus_id: UUID, on: date) -> list[SectionInfo]:
    """Sections of the campus in the year of the date, as far as the person reaches them."""
    school_id = ctx.grants.hierarchy.campus_schools.get(campus_id)
    if school_id is None:
        raise not_found()
    if not ctx.grants.allows("attendance.view", access.campus(school_id, campus_id)):
        raise not_found()
    own = reach.own_sections(ctx)
    return [
        section
        for year in academics.years_of(ctx, school_id)
        if year.starts_on <= on <= year.ends_on
        for section in academics.section_ids(ctx, year.id).values()
        if section.campus_id == campus_id and section.active and reach.reaches(ctx, section, own)
    ]


def _registers(ctx: Context, sections: list[SectionInfo], on: date) -> dict[UUID, Register]:
    query = select(Register).where(
        Register.section_id.in_([x.id for x in sections]), Register.on == on
    )
    return {r.section_id: r for r in ctx.db.scalars(query)}


def day(ctx: Context, campus_id: UUID, on: date | None = None) -> Any:
    on = on or academics.today(ctx)
    sections = _sections(ctx, campus_id, on)
    found = _registers(ctx, sections, on)
    present: dict[UUID, set[UUID]] = {x.id: set() for x in sections}
    for stay in students.stays(ctx, list(present), on, on):
        present[stay.section_id].add(stay.student_id)
    marks: dict[UUID, dict[UUID, str]] = {r.id: {} for r in found.values()}
    for mark in ctx.db.scalars(select(Mark).where(Mark.register_id.in_(marks))):
        marks[mark.register_id][mark.student_id] = mark.status
    markers = identity.get_users(ctx.db, {r.marked_by for r in found.values()})
    teachers = academics.class_teachers(ctx, sections, on)
    days = {x.year.id: reach.school_days(ctx, x.year) for x in sections}
    result = []
    for x in sections:
        register, kind = found.get(x.id), reach.day_kind(days[x.year.id], x, on)[0]
        given = marks[register.id] if register else {}
        # Only students with a place today count, whoever was marked before a move (R2).
        counts = Counter(given[i] for i in present[x.id] if i in given)
        result.append(
            {
                "section_id": x.id,
                "class_name": x.class_name,
                "section_name": x.name,
                "day": kind,
                "marked": register is not None,
                "marked_by": markers[register.marked_by].full_name if register else None,
                "marked_at": register.marked_at if register else None,
                "counts": {
                    **{status: counts[status] for status in STATUSES},
                    "not_marked": len(present[x.id]) - counts.total(),
                },
                "class_teacher": teachers[x.id][1] if x.id in teachers else None,
            }
        )
    return {"campus_id": campus_id, "on": on, "sections": result}


def absences(ctx: Context, campus_id: UUID, on: date | None = None) -> Any:
    """Absent without leave, with whom to call for those who may see it."""
    on = on or academics.today(ctx)
    result = []
    sections = _sections(ctx, campus_id, on)
    found = _registers(ctx, sections, on)
    latest = _latest(ctx, [r.id for r in found.values()])
    away: dict[UUID, set[UUID]] = {}
    for register_id, student_id in ctx.db.execute(
        select(Mark.register_id, Mark.student_id).where(
            Mark.register_id.in_([r.id for r in found.values()]), Mark.status == "absent"
        )
    ):
        away.setdefault(register_id, set()).add(student_id)
    placed: dict[UUID, dict[UUID, students.Stay]] = {}
    for stay in students.stays(ctx, list(found), on, on):
        placed.setdefault(stay.section_id, {})[stay.student_id] = stay
    for section in sections:
        register = found.get(section.id)
        if register is None or not (absent := away.get(register.id)):
            continue
        stays = placed.get(section.id, {})
        people = students.people_of(ctx, section, [x for i, x in stays.items() if i in absent])
        contacts = students.main_contacts(ctx, list(people.values()))
        for person in people.values():
            result.append(
                {
                    "student_id": person.id,
                    "full_name": person.name,
                    "section_id": section.id,
                    "class_name": section.class_name,
                    "section_name": section.name,
                    "roll_number": stays[person.id].roll_number,
                    "main_contact": contacts.get(person.id),
                    "last_result": latest.get((register.id, person.id)),
                }
            )
    return result


def _latest(ctx: Context, register_ids: list[UUID]) -> dict[tuple[UUID, UUID], dict[str, Any]]:
    row = AbsenceContact
    rows = ctx.db.scalars(
        select(row).where(row.register_id.in_(register_ids)).order_by(row.recorded_at, row.id)
    ).all()
    names = identity.get_users(ctx.db, {r.recorded_by for r in rows})
    return {
        (r.register_id, r.student_id): _described(r, names[r.recorded_by].full_name) for r in rows
    }


def _described(row: AbsenceContact, by: str) -> dict[str, Any]:
    return {
        "result": row.result,
        "kind": row.kind,
        "note": row.note,
        "by": by,
        "at": row.recorded_at,
    }


def contact(ctx: Context, section_id: UUID, on: date, body: s.ContactCreate) -> Any:
    section = reach.view_section(ctx, section_id)
    section = academics.change_section(ctx, section.id, "attendance.mark")
    register = registers.require_register(ctx, section_id, on)
    seen = students.see(ctx, body.student_id)
    mark = registers.marks_of(ctx, register).get(body.student_id)
    if mark is None:
        raise not_found()
    if mark.status != "absent":
        raise conflict("status_conflict")
    row = AbsenceContact(
        id=uuid7(),
        organization_id=ctx.organization.id,
        register_id=register.id,
        student_id=body.student_id,
        result=body.result,
        kind=body.kind,
        note=body.note,
        recorded_by=ctx.user.id,
        recorded_at=clock.now(),
    )
    ctx.db.add(row)
    ctx.db.flush()
    new = {"on": on, "result": body.result, "kind": body.kind, "note": body.note}
    students.record(ctx, seen, "absence.contacted", new=new)
    return _described(row, ctx.user.full_name)
