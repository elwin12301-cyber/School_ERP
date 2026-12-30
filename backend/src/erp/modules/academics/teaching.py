"""Who teaches what, from when, and what is still missing (Story 4).

Whether an assignment has effect is worked out each time from its dates, the account and the
person's current roles. Nothing is stored that could fall out of step (research R5).
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import or_, select

from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics.class_setup import (
    class_subjects,
    describe_subject,
    record_teaching,
)
from erp.modules.academics.models import (
    AcademicYear,
    ClassSubject,
    Section,
    TeacherAssignment,
    YearClass,
)
from erp.modules.academics.scope import change_section, covers_campus, today, view_section
from erp.modules.access import public as access
from erp.modules.identity import public as identity
from erp.modules.organizations import public as organizations

ONE_DAY = timedelta(days=1)


@dataclass(frozen=True)
class Gaps:
    needs_class_teacher: bool
    subjects: list[ClassSubject]


def _on(row: TeacherAssignment, day: date) -> bool:
    return row.starts_on <= day and (row.ends_on is None or day <= row.ends_on)


def available(ctx: Context, school_id: UUID, campus_id: UUID) -> set[UUID]:
    """Active people with an active role covering the campus (FR-016)."""
    return identity.active_ids(
        ctx.db, access.user_ids_covering_campus(ctx.db, school_id, campus_id)
    )


def _names(ctx: Context, rows: Sequence[TeacherAssignment]) -> dict[UUID, str]:
    found = identity.get_users(ctx.db, {r.user_id for r in rows})
    return {id_: user.full_name for id_, user in found.items()}


def _subject_names(ctx: Context, rows: Sequence[TeacherAssignment]) -> dict[UUID | None, str]:
    """Also of subjects that the class no longer teaches."""
    ids = {r.class_subject_id for r in rows if r.class_subject_id}
    query = select(ClassSubject.id, ClassSubject.subject_name).where(ClassSubject.id.in_(ids))
    return {id_: name for id_, name in ctx.db.execute(query).tuples()}


def _describe(
    ctx: Context, rows: Sequence[TeacherAssignment], section: Section, year: AcademicYear
) -> list[dict[str, Any]]:
    people, subjects = _names(ctx, rows), _subject_names(ctx, rows)
    active = year.status == "current" and section.status == "active"
    able = available(ctx, section.school_id, section.campus_id) if active else set()
    now = today(ctx)
    return [
        {
            "id": r.id,
            "section_id": r.section_id,
            "user_id": r.user_id,
            "full_name": people[r.user_id],
            "class_subject_id": r.class_subject_id,
            "subject_name": subjects.get(r.class_subject_id),
            "starts_on": r.starts_on,
            "ends_on": r.ends_on,
            "effective": r.user_id in able and _on(r, now),
        }
        for r in rows
    ]


def _assignments(ctx: Context, *section_ids: UUID) -> list[TeacherAssignment]:
    query = select(TeacherAssignment).where(TeacherAssignment.section_id.in_(section_ids))
    return list(
        ctx.db.scalars(query.order_by(TeacherAssignment.starts_on.desc(), TeacherAssignment.id))
    )


def gaps(
    ctx: Context,
    year: AcademicYear,
    sections: Sequence[Section],
    rows: Sequence[TeacherAssignment] | None = None,
) -> dict[UUID, Gaps]:
    """What each section lacks today, or on the nearest day of the year."""
    day = min(max(today(ctx), year.starts_on), year.ends_on)
    active = [s for s in sections if s.status == "active"]
    if rows is None:
        rows = _assignments(ctx, *(s.id for s in active))
    subjects = class_subjects(ctx, {s.year_class_id for s in active})
    able = {c: available(ctx, year.school_id, c) for c in {s.campus_id for s in active}}
    campuses = {s.id: s.campus_id for s in active}
    covered = {
        (r.section_id, r.class_subject_id)
        for r in rows
        if r.section_id in campuses and _on(r, day) and r.user_id in able[campuses[r.section_id]]
    }
    return {
        s.id: Gaps(
            (s.id, None) not in covered,
            [x for x in subjects[s.year_class_id] if (s.id, x.id) not in covered],
        )
        for s in active
    }


def missing(ctx: Context, year: AcademicYear) -> list[dict[str, Any]] | None:
    """Sections that need teachers (FR-019). None without the permission to see teachers."""
    if not ctx.grants.holds_in_school("teaching.view", year.school_id):
        return None
    query = (
        select(Section, YearClass)
        .join(YearClass, YearClass.id == Section.year_class_id)
        .where(YearClass.year_id == year.id, Section.status == "active")
        .order_by(YearClass.position, YearClass.class_name, YearClass.board_name, Section.name)
    )
    seen = [
        (section, year_class)
        for section, year_class in ctx.db.execute(query)
        if covers_campus(ctx, "teaching.view", year.school_id, section.campus_id)
    ]
    found = gaps(ctx, year, [section for section, _ in seen])
    return [
        {
            "section_id": section.id,
            "class_name": year_class.class_name,
            "board_name": year_class.board_name,
            "section_name": section.name,
            "campus_id": section.campus_id,
            "needs_class_teacher": found[section.id].needs_class_teacher,
            "subjects_without_teacher": len(found[section.id].subjects),
        }
        for section, year_class in seen
        if found[section.id].needs_class_teacher or found[section.id].subjects
    ]


def of_section(ctx: Context, section_id: UUID) -> dict[str, Any]:
    section, _, year = view_section(ctx, section_id)
    scope = access.campus(section.school_id, section.campus_id)
    access.require(ctx.grants, "teaching.view", scope)
    rows = _assignments(ctx, section.id)
    lacking = gaps(ctx, year, [section], rows).get(section.id, Gaps(False, []))
    return {
        "assignments": _describe(ctx, rows, section, year),
        "needs_class_teacher": lacking.needs_class_teacher,
        "subjects_without_teacher": [describe_subject(s) for s in lacking.subjects],
    }


# Changing


@dataclass(frozen=True)
class Place:
    section: Section
    year_class: YearClass
    year: AcademicYear


def assign(
    ctx: Context, section_id: UUID, user_id: UUID, starts_on: date, class_subject_id: UUID | None
) -> dict[str, Any]:
    place = Place(*change_section(ctx, section_id, "teaching.assign"))
    section, year = place.section, place.year
    if section.status != "active":
        raise conflict("status_conflict")
    if not year.starts_on <= starts_on <= year.ends_on:
        raise invalid("starts_on", "outside_dates")
    subject = None
    if class_subject_id:
        taught = class_subjects(ctx, [section.year_class_id])[section.year_class_id]
        subject = next((s.subject_name for s in taught if s.id == class_subject_id), None)
        if subject is None:
            raise invalid("class_subject_id", "unknown")
    if user_id not in available(ctx, section.school_id, section.campus_id):
        raise conflict("staff_not_available")
    same_work = [
        r
        for r in _assignments(ctx, section.id)
        if r.class_subject_id == class_subject_id
        and (class_subject_id is None or r.user_id == user_id)
        and (r.ends_on is None or r.ends_on >= starts_on)
    ]
    people = _names(ctx, same_work)
    for earlier in same_work:
        # A new class teacher replaces the present one. Anything else that overlaps is a mistake.
        if class_subject_id or earlier.starts_on >= starts_on:
            raise conflict("dates_overlap", item=people[earlier.user_id])
        earlier.ends_on = starts_on - ONE_DAY
        ctx.db.flush()
        record_teaching(
            ctx,
            "ended",
            earlier,
            place.section,
            place.year_class,
            place.year,
            people[earlier.user_id],
            None,
        )
    row = TeacherAssignment(
        id=uuid7(),
        organization_id=ctx.organization.id,
        year_class_id=section.year_class_id,
        section_id=section.id,
        user_id=user_id,
        class_subject_id=class_subject_id,
        starts_on=starts_on,
    )
    ctx.db.add(row)
    ctx.db.flush()
    shown = _describe(ctx, [row], section, year)[0]
    record_teaching(
        ctx,
        "assigned",
        row,
        place.section,
        place.year_class,
        place.year,
        shown["full_name"],
        subject,
    )
    return shown


def _change(ctx: Context, assignment_id: UUID) -> tuple[TeacherAssignment, Place]:
    query = select(TeacherAssignment).where(TeacherAssignment.id == assignment_id)
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    place = Place(*change_section(ctx, row.section_id, "teaching.assign"))
    row = ctx.db.scalars(query).one_or_none()
    if row is None:  # deleted while this request waited
        raise not_found()
    return row, place


def end(ctx: Context, assignment_id: UUID, last_day: date) -> dict[str, Any]:
    row, place = _change(ctx, assignment_id)
    if last_day < row.starts_on:
        raise invalid("last_day", "before_first")
    if last_day > place.year.ends_on:
        raise invalid("last_day", "outside_dates")
    row.ends_on = last_day
    ctx.db.flush()
    shown = _describe(ctx, [row], place.section, place.year)[0]
    record_teaching(
        ctx,
        "ended",
        row,
        place.section,
        place.year_class,
        place.year,
        shown["full_name"],
        shown["subject_name"],
    )
    return shown


def remove(ctx: Context, assignment_id: UUID) -> None:
    """Only work that has not started. Everything else stays in the history."""
    row, place = _change(ctx, assignment_id)
    if row.starts_on <= today(ctx):
        raise conflict("status_conflict")
    shown = _describe(ctx, [row], place.section, place.year)[0]
    ctx.db.delete(row)
    ctx.db.flush()
    record_teaching(
        ctx,
        "removed",
        row,
        place.section,
        place.year_class,
        place.year,
        shown["full_name"],
        shown["subject_name"],
    )


def staff(ctx: Context, campus_id: UUID, q: str | None) -> list[dict[str, Any]]:
    """People to choose from when assigning a teacher at a campus."""
    school_id = ctx.grants.hierarchy.campus_schools.get(campus_id)
    if school_id is None or not covers_campus(ctx, "academic.view", school_id, campus_id):
        raise not_found()
    access.require(ctx.grants, "teaching.assign", access.campus(school_id, campus_id))
    ids = access.user_ids_covering_campus(ctx.db, school_id, campus_id)
    found = identity.search_active(ctx.db, ids, q, 50)
    return [{"id": i, "full_name": name, "username": username} for i, name, username in found]


def own(ctx: Context) -> list[dict[str, Any]]:
    """The signed-in person's present and coming work in current years (FR-018)."""
    row = TeacherAssignment
    found = ctx.db.execute(
        select(row, Section, YearClass, ClassSubject.subject_name)
        .join(Section, Section.id == row.section_id)
        .join(YearClass, YearClass.id == Section.year_class_id)
        .join(AcademicYear, AcademicYear.id == YearClass.year_id)
        .outerjoin(ClassSubject, ClassSubject.id == row.class_subject_id)
        .where(
            row.user_id == ctx.user.id,
            AcademicYear.status == "current",
            Section.status == "active",
            or_(row.ends_on.is_(None), row.ends_on >= today(ctx)),
        )
        .order_by(
            YearClass.position,
            YearClass.class_name,
            Section.name,
            ClassSubject.subject_name.nulls_first(),
            row.starts_on,
        )
    ).all()
    places = {(s.school_id, s.campus_id) for _, s, _, _ in found}
    covered = {c for school, c in places if ctx.user.id in available(ctx, school, c)}
    campuses = organizations.campus_names(ctx.db, covered)
    schools = ctx.grants.hierarchy.school_names
    return [
        {
            "section_id": section.id,
            "class_name": year_class.class_name,
            "section_name": section.name,
            "campus_name": campuses[section.campus_id],
            "school_name": schools[section.school_id],
            "subject_name": subject,
            "starts_on": assignment.starts_on,
            "ends_on": assignment.ends_on,
        }
        for assignment, section, year_class, subject in found
        if section.campus_id in covered
    ]
