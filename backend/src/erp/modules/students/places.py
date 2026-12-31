"""Places in classes: enrolment, moves and roll numbers (FR-011 to FR-016)."""

from collections.abc import Collection, Sequence
from datetime import date, timedelta
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import func, or_, select, text

from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import SectionInfo
from erp.modules.access import public as access
from erp.modules.audit.public import Event, changes
from erp.modules.students import describe, rules, visibility
from erp.modules.students import schemas as s
from erp.modules.students.models import Admission, Enrolment, Student, SubjectChoice
from erp.modules.students.visibility import Seen

ONE_DAY = timedelta(days=1)


def values_of(row: Enrolment, section: SectionInfo) -> dict[str, Any]:
    return {
        "year": section.year.name,
        "class": section.class_name,
        "section": section.name,
        "starts_on": row.starts_on,
        "ends_on": row.ends_on,
        "roll_number": row.roll_number,
    }


def check_seats(ctx: Context, section: SectionInfo, more: int, from_day: date) -> bool:
    """Whether the section still has enough seats. Going over is a warning, not a refusal."""
    if section.capacity is None:
        return True
    taken = ctx.db.scalar(
        select(func.count(Enrolment.student_id.distinct())).where(
            Enrolment.section_id == section.id, Enrolment.ends_on >= from_day
        )
    )
    return (taken or 0) + more <= section.capacity


def place(
    ctx: Context,
    section: SectionInfo,
    students: Sequence[Seen],
    starts_on: date,
    *,
    over_capacity: bool,
    decision: str | None = None,
) -> list[Enrolment]:
    """Give every student a place, or none. The year is open and the school locked."""
    year, now = section.year, academics.today(ctx)
    if not section.active:
        raise conflict("status_conflict")
    if not year.starts_on <= starts_on <= year.ends_on:
        raise invalid("starts_on", "outside_dates")
    if not over_capacity and not check_seats(ctx, section, len(students), starts_on):
        raise conflict("section_full", seats=str(section.capacity))
    added = []
    for seen in students:
        admission = seen.admission
        if not seen.latest or admission.school_id != section.school_id:
            raise conflict("not_present", item=seen.name)
        if admission.last_day and admission.last_day < starts_on:
            raise conflict("not_present", item=seen.name)
        if starts_on < admission.joined_on:
            raise invalid("starts_on", "before_joining")
        ends_on = min(year.ends_on, admission.last_day or year.ends_on)
        clash = select(Enrolment.id).where(
            Enrolment.student_id == seen.student.id,
            Enrolment.starts_on <= ends_on,
            Enrolment.ends_on >= starts_on,
        )
        if ctx.db.scalar(clash.limit(1)):
            raise conflict("has_place", item=seen.name)
        change_campus(ctx, admission, section, starts_on, now)
        row = Enrolment(
            id=uuid7(),
            organization_id=ctx.organization.id,
            student_id=seen.student.id,
            admission_id=admission.id,
            school_id=section.school_id,
            year_id=year.id,
            year_class_id=section.year_class_id,
            section_id=section.id,
            starts_on=starts_on,
            ends_on=ends_on,
            version=1,
        )
        ctx.db.add(row)
        added.append(row)
    ctx.db.flush()
    for seen, row in zip(students, added, strict=True):
        new = values_of(row, section) | ({"decision": decision} if decision else {})
        visibility.record(ctx, seen, "enrolment.created", new=new)
    return added


def change_campus(
    ctx: Context, admission: Admission, section: SectionInfo, starts_on: date, now: date
) -> None:
    """A place at another campus moves the student there: at once, or with the new year (R13)."""
    if admission.campus_id == section.campus_id:
        return
    access.require(ctx.grants, "student.enrol", access.campus(section.school_id, section.campus_id))
    if section.year.status == "planned":
        return
    if starts_on > now:
        raise invalid("starts_on", "campus_move_ahead")
    admission.campus_id = section.campus_id
    admission.version += 1


def _students(ctx: Context, ids: Collection[UUID]) -> list[Seen]:
    """Students named in a request, all of whom the person may enrol. Locked in one order."""
    ctx.db.flush()
    ctx.db.execute(
        select(Student.id).where(Student.id.in_(ids)).order_by(Student.id).with_for_update()
    )
    ctx.db.expire_all()
    found = visibility.many(ctx, ids)
    if len(found) != len(set(ids)):
        raise invalid("student_ids", "unknown")
    for seen in found.values():
        access.require(ctx.grants, "student.enrol", seen.scope)
    return [found[i] for i in ids]


def enrol(ctx: Context, section_id: UUID, body: s.Enrol) -> Any:
    section = academics.change_section(ctx, section_id, "student.enrol")
    students = _students(ctx, body.student_ids)
    place(ctx, section, students, body.starts_on, over_capacity=body.over_capacity)
    return listing(ctx, section_id, body.starts_on)


def change(ctx: Context, enrolment_id: UUID) -> tuple[Seen, Enrolment, SectionInfo]:
    query = select(Enrolment).where(Enrolment.id == enrolment_id)
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    visibility.see(ctx, row.student_id)
    section = academics.change_section(ctx, row.section_id, "student.enrol")
    seen = visibility.change(ctx, row.student_id, "student.enrol")
    row = ctx.db.scalars(query).one_or_none()
    if row is None or row.admission_id != seen.admission.id:
        raise not_found()
    return seen, row, section


def _check(row: Enrolment, version: int) -> None:
    if row.version != version:
        raise conflict("changed")
    row.version += 1


def move(ctx: Context, enrolment_id: UUID, body: s.Move) -> Any:
    seen, row, old = change(ctx, enrolment_id)
    new = academics.change_section(ctx, body.section_id, "student.enrol")
    _check(row, body.version)
    if new.id == old.id or new.year.id != old.year.id:
        raise invalid("section_id", "unknown")
    if not new.active:
        raise conflict("status_conflict")
    if not row.starts_on <= body.starts_on <= row.ends_on:
        raise invalid("starts_on", "outside_dates")
    if not body.over_capacity and not check_seats(ctx, new, 1, body.starts_on):
        raise conflict("section_full", seats=str(new.capacity))
    before, ends_on = values_of(row, old), row.ends_on
    change_campus(ctx, seen.admission, new, body.starts_on, academics.today(ctx))
    if body.starts_on == row.starts_on:
        ctx.db.delete(row)
    else:
        row.ends_on = body.starts_on - ONE_DAY
    ctx.db.flush()
    moved = Enrolment(
        id=uuid7(),
        organization_id=ctx.organization.id,
        student_id=row.student_id,
        admission_id=row.admission_id,
        school_id=new.school_id,
        year_id=new.year.id,
        year_class_id=new.year_class_id,
        section_id=new.id,
        starts_on=body.starts_on,
        ends_on=ends_on,
        version=1,
    )
    ctx.db.add(moved)
    ctx.db.flush()
    visibility.record(ctx, seen, "enrolment.moved", old=before, new=values_of(moved, new))
    return describe.place(moved, new)


def update(ctx: Context, enrolment_id: UUID, body: s.PlaceUpdate) -> Any:
    seen, row, section = change(ctx, enrolment_id)
    _check(row, body.version)
    before = values_of(row, section)
    values = s.given(body, "roll_number")
    if number := values.get("roll_number"):
        taken = select(Enrolment.id).where(
            Enrolment.section_id == row.section_id,
            Enrolment.roll_number == number,
            Enrolment.student_id != row.student_id,
        )
        if ctx.db.scalar(taken.limit(1)):
            raise conflict("roll_number_taken")
    if first := values.get("starts_on"):
        if not section.year.starts_on <= first <= row.ends_on:
            raise invalid("starts_on", "outside_dates")
        if first < seen.admission.joined_on:
            raise invalid("starts_on", "before_joining")
        clash = select(Enrolment.id).where(
            Enrolment.student_id == row.student_id,
            Enrolment.id != row.id,
            Enrolment.starts_on <= row.ends_on,
            Enrolment.ends_on >= first,
        )
        if ctx.db.scalar(clash.limit(1)):
            raise conflict("has_place")
    for key, value in values.items():
        setattr(row, key, value)
    ctx.db.flush()
    old, new = changes(before, values_of(row, section))
    if new:
        place_names = {k: before[k] for k in ("year", "class", "section")}
        visibility.record(ctx, seen, "enrolment.updated", old=old, new={**place_names, **new})
    return describe.place(row, section)


def remove(ctx: Context, enrolment_id: UUID) -> None:
    """A place that starts today or later. An earlier place that was cut short is restored."""
    seen, row, section = change(ctx, enrolment_id)
    if row.starts_on < academics.today(ctx):
        raise conflict("status_conflict")
    old, first, last = values_of(row, section), row.starts_on, row.ends_on
    ctx.db.delete(row)
    ctx.db.flush()
    earlier = ctx.db.scalars(
        select(Enrolment).where(
            Enrolment.admission_id == seen.admission.id,
            Enrolment.year_id == section.year.id,
            Enrolment.ends_on == first - ONE_DAY,
        )
    ).one_or_none()
    if earlier:
        earlier.ends_on = last
        earlier.version += 1
        ctx.db.flush()
    visibility.record(ctx, seen, "enrolment.removed", old=old)


# The list of a section


def _nearest(section: SectionInfo, day: date) -> date:
    return min(max(day, section.year.starts_on), section.year.ends_on)


def on_day(ctx: Context, section: SectionInfo, day: date) -> dict[UUID, Enrolment]:
    """Places in the section on a day, by student."""
    rows = ctx.db.scalars(
        select(Enrolment).where(
            Enrolment.section_id == section.id, Enrolment.starts_on <= day, Enrolment.ends_on >= day
        )
    )
    return {row.student_id: row for row in rows}


def _with_place(ctx: Context, rows: Collection[Enrolment]) -> list[Seen]:
    """For a list of an earlier date: each student with the admission of that place."""
    found = ctx.db.execute(
        select(Student, Admission)
        .join(Admission, Admission.student_id == Student.id)
        .where(Admission.id.in_({r.admission_id for r in rows}))
    ).tuples()
    return visibility.rights(ctx, found.all())


def listing(ctx: Context, section_id: UUID, on: date | None = None) -> Any:
    """Who is or was in the section on a date. A teacher sees only the students of today."""
    section = academics.sections(ctx, [section_id]).get(section_id)
    if section is None:
        raise not_found()
    now = academics.today(ctx)
    everyone = ctx.grants.allows(
        "student.view_all", access.campus(section.school_id, section.campus_id)
    )
    teaches = any(w.section_id == section_id for w in academics.own_work(ctx))
    if not everyone and (not teaches or on not in (None, now)):
        raise not_found()
    day = on or _nearest(section, now)
    if not section.year.starts_on <= day <= section.year.ends_on:
        raise invalid("on", "outside_dates")
    rows = on_day(ctx, section, day)
    if everyone:
        seen = _with_place(ctx, rows.values())
    else:
        seen = list(visibility.many(ctx, rows.keys()).values())
    seen.sort(key=lambda x: (rows[x.student.id].roll_number or 10_000, rules.search_form(x.name)))
    shown = {x.admission.id: rows[x.student.id] for x in seen}
    offered = academics.subjects(ctx, [section.year_class_id])[section.year_class_id]
    missing = 0
    if offered.has_choice:
        chosen = ctx.db.scalar(
            select(func.count()).where(
                SubjectChoice.year_class_id == section.year_class_id,
                SubjectChoice.student_id.in_(rows.keys()),
            )
        )
        missing = len(rows) - (chosen or 0)
    return {
        "section_id": section.id,
        "on": day,
        "capacity": section.capacity,
        "students": describe.summaries(ctx, seen, shown),
        "needs_choices": missing,
    }


def give_roll_numbers(ctx: Context, section_id: UUID, body: s.RollNumbers) -> Any:
    """Number the students present now. Numbers of students who left the section stay theirs."""
    section = academics.change_section(ctx, section_id, "student.enrol")
    present = on_day(ctx, section, _nearest(section, academics.today(ctx)))
    seen = _with_place(ctx, present.values())
    if body.order == "name":
        seen.sort(key=lambda x: (rules.search_form(x.name), x.student.id))
    else:
        seen.sort(key=lambda x: rules.natural(x.admission.number_key))
    ids = {row.id for row in present.values()}
    reserved = ctx.db.scalars(
        select(Enrolment.roll_number).where(
            Enrolment.section_id == section.id,
            Enrolment.roll_number.is_not(None),
            Enrolment.id.not_in(ids),
        )
    )
    numbers = rules.next_numbers(len(seen), [n for n in reserved if n])
    result = []
    ctx.db.execute(text("SET CONSTRAINTS ex_enrolments_roll DEFERRED"))
    for x, number in zip(seen, numbers, strict=True):
        row = present[x.student.id]
        result.append(
            {
                "enrolment_id": row.id,
                "full_name": x.name,
                "roll_number": number,
                "before": row.roll_number,
            }
        )
        if row.roll_number != number:
            row.roll_number = number
            row.version += 1
    ctx.db.flush()
    ctx.db.execute(text("SET CONSTRAINTS ex_enrolments_roll IMMEDIATE"))
    ctx.record(
        Event(
            "enrolment.numbered",
            "success",
            "section",
            section.id,
            section.school_id,
            section.campus_id,
            new={
                "year": section.year.name,
                "class": section.class_name,
                "section": section.name,
                "students": len(result),
                "order": body.order,
            },
        )
    )
    if body.preview:
        ctx.db.rollback()
    return result


def undecided(ctx: Context, closing: UUID, following: UUID, last_day: date) -> set[UUID]:
    """Students in a class on the last day who neither continue nor leave (research R13)."""
    later = select(Enrolment.student_id).where(Enrolment.year_id == following)
    query = (
        select(Enrolment.student_id)
        .join(Admission, Admission.id == Enrolment.admission_id)
        .where(
            Enrolment.year_id == closing,
            Enrolment.ends_on == last_day,
            or_(Admission.last_day.is_(None), Admission.last_day > last_day),
            Enrolment.student_id.not_in(later),
        )
    )
    return set(ctx.db.scalars(query))
