"""What each class teaches in one year: its subjects and subject combinations (Story 3).

A preview does the whole change, reads the result and then undoes it. It therefore shows exactly
what saving would do (research R8).
"""

from collections import Counter, defaultdict
from collections.abc import Collection, Mapping, Sequence
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import delete, or_, select

from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import registry, rules
from erp.modules.academics.models import (
    AcademicYear,
    ClassSubject,
    Combination,
    CombinationSubject,
    SchoolBoard,
    SchoolClass,
    Section,
    Subject,
    TeacherAssignment,
    YearClass,
)
from erp.modules.academics.scope import (
    change_year,
    check_version,
    chosen_class,
    covers_campus,
    school_class,
    today,
    view_year,
)
from erp.modules.audit.public import Event, changes
from erp.modules.identity import public as identity

type Wanted = Mapping[UUID, str]  # subject: compulsory or optional


def find_year_class(ctx: Context, year: AcademicYear, item: SchoolClass) -> YearClass | None:
    query = select(YearClass).where(YearClass.year_id == year.id, YearClass.class_id == item.id)
    return ctx.db.scalars(query).one_or_none()


def new_year_class(year: AcademicYear, item: SchoolClass, board_name: str) -> YearClass:
    return YearClass(
        id=uuid7(),
        organization_id=year.organization_id,
        school_id=year.school_id,
        year_id=year.id,
        class_id=item.id,
        class_name=item.name,
        board_name=board_name,
        position=item.position,
        version=1,
    )


def use_in_year(ctx: Context, year: AcademicYear, item: SchoolClass) -> YearClass:
    """The class's row for the year, created when the year first needs it."""
    row = find_year_class(ctx, year, item)
    if row is None:
        name = ctx.db.scalars(select(SchoolBoard.name).where(SchoolBoard.id == item.board_id))
        row = new_year_class(year, item, name.one())
        ctx.db.add(row)
        ctx.db.flush()
    return row


# Viewing


def describe_subject(row: ClassSubject) -> dict[str, Any]:
    return {
        "id": row.id,
        "subject_id": row.subject_id,
        "name": row.subject_name,
        "code": row.subject_code,
        "requirement": row.requirement,
    }


def describe_combination(row: Combination, subject_ids: Sequence[UUID]) -> dict[str, Any]:
    return {
        "id": row.id,
        "name": row.name,
        "status": row.status,
        "class_subject_ids": subject_ids,
        "version": row.version,
    }


def class_subjects(
    ctx: Context, year_class_ids: Collection[UUID]
) -> dict[UUID, list[ClassSubject]]:
    """Subjects taught now, by class."""
    result: dict[UUID, list[ClassSubject]] = defaultdict(list)
    query = select(ClassSubject).where(
        ClassSubject.year_class_id.in_(year_class_ids), ClassSubject.status == "active"
    )
    for row in ctx.db.scalars(query.order_by(ClassSubject.subject_name, ClassSubject.id)):
        result[row.year_class_id].append(row)
    return result


def _combinations(ctx: Context, year_class_ids: Collection[UUID]) -> dict[UUID, list[Any]]:
    members: dict[UUID, list[UUID]] = defaultdict(list)
    for combination_id, class_subject_id in ctx.db.execute(
        select(CombinationSubject.combination_id, CombinationSubject.class_subject_id)
        .join(ClassSubject, ClassSubject.id == CombinationSubject.class_subject_id)
        .where(CombinationSubject.year_class_id.in_(year_class_ids))
        .order_by(ClassSubject.subject_name, ClassSubject.id)
    ):
        members[combination_id].append(class_subject_id)
    result: dict[UUID, list[Any]] = defaultdict(list)
    query = select(Combination).where(Combination.year_class_id.in_(year_class_ids))
    for row in ctx.db.scalars(query.order_by(Combination.name, Combination.id)):
        result[row.year_class_id].append(describe_combination(row, members[row.id]))
    return result


def offered(ctx: Context, year: AcademicYear) -> list[tuple[YearClass, int]]:
    """Classes of the year with their versions. A past year shows only the classes it had."""
    query = select(YearClass).where(YearClass.year_id == year.id)
    found = [(row, row.version) for row in ctx.db.scalars(query)]
    if year.status in rules.FOLLOWS_NAMES:
        used = {row.class_id for row, _ in found}
        others = ctx.db.execute(
            select(SchoolClass, SchoolBoard.name)
            .join(SchoolBoard, SchoolBoard.id == SchoolClass.board_id)
            .where(SchoolClass.school_id == year.school_id, SchoolClass.status == "active")
        )
        # Not saved: the row is created when the class first gets a subject or section.
        found += [(new_year_class(year, c, b), 0) for c, b in others if c.id not in used]
    return sorted(found, key=lambda x: (x[0].position, x[0].class_name, x[0].board_name))


def describe_year(ctx: Context, year: AcademicYear) -> list[dict[str, Any]]:
    rows = offered(ctx, year)
    ids = [row.id for row, _ in rows]
    subjects, combinations = class_subjects(ctx, ids), _combinations(ctx, ids)
    sections = Counter(
        year_class_id
        for year_class_id, campus_id in ctx.db.execute(
            select(Section.year_class_id, Section.campus_id).where(
                Section.year_class_id.in_(ids), Section.status == "active"
            )
        )
        if covers_campus(ctx, "academic.view", year.school_id, campus_id)
    )
    return [
        {
            "class_id": row.class_id,
            "year_id": year.id,
            "name": row.class_name,
            "board_name": row.board_name,
            "position": row.position,
            "section_count": sections[row.id],
            "subjects": [describe_subject(s) for s in subjects[row.id]],
            "combinations": combinations[row.id],
            "version": version,
        }
        for row, version in rows
    ]


def listing(ctx: Context, year_id: UUID) -> list[dict[str, Any]]:
    return describe_year(ctx, view_year(ctx, year_id))


def get(ctx: Context, year_id: UUID, class_id: UUID) -> dict[str, Any]:
    for item in listing(ctx, year_id):
        if item["class_id"] == class_id:
            return item
    raise not_found()


# Subjects of a class


def _changeable(ctx: Context, year: AcademicYear, class_id: UUID) -> SchoolClass:
    """The class, if this year offers it."""
    item = school_class(ctx, year.school_id, class_id)
    if item.status != "active" and find_year_class(ctx, year, item) is None:
        raise not_found()
    return item


def _open_row(ctx: Context, year: AcademicYear, item: SchoolClass, version: int | None) -> Any:
    """The class's row, with its version raised. A class not used yet has version 0."""
    row = find_year_class(ctx, year, item)
    if row is None:
        if version:
            raise conflict("changed")
        return use_in_year(ctx, year, item)
    check_version(row, row.version if version is None else version)
    return row


def _replace(
    ctx: Context, year: AcademicYear, row: YearClass, wanted: Wanted, preview: bool = False
) -> dict[str, Any]:
    """Make the class teach exactly these subjects, and report what changed.

    A subject that students take cannot be removed. A preview says how many students that is.
    """
    known = {
        s.subject_id: s
        for s in ctx.db.scalars(select(ClassSubject).where(ClassSubject.year_class_id == row.id))
    }
    chosen = {
        s.id: s
        for s in ctx.db.scalars(
            select(Subject).where(Subject.school_id == year.school_id, Subject.id.in_(wanted))
        )
    }
    added, changed, removed, affected, students = [], [], [], [], 0
    for subject_id, requirement in wanted.items():
        subject, taught = chosen.get(subject_id), known.get(subject_id)
        active = taught is not None and taught.status == "active"
        if subject is None or (subject.status != "active" and not active):
            raise invalid("subjects", "unknown")
        if taught is None:
            taught = ClassSubject(
                id=uuid7(),
                organization_id=ctx.organization.id,
                school_id=year.school_id,
                year_class_id=row.id,
                subject_id=subject_id,
                requirement=requirement,
            )
            ctx.db.add(taught)
        if not active:
            # In a reopened year, too, a subject added now has today's name.
            taught.subject_name, taught.subject_code = subject.name, subject.code
            taught.status = "active"
            added.append(taught.subject_name)
        elif taught.requirement != requirement:
            changed.append(taught.subject_name)
        taught.requirement = requirement
    ctx.db.flush()
    for subject_id, taught in known.items():
        if subject_id not in wanted and taught.status == "active":
            taking = registry.students_using(ctx, "class_subject", taught.id)
            if taking and not preview:
                raise conflict("in_use", item=taught.subject_name, students=str(taking))
            students += taking
            removed.append(taught.subject_name)
            affected += _end_teaching(ctx, year, row, taught)
            _remove_subject(ctx, taught, keep=taking > 0)
    result = {
        "class_id": row.class_id,
        "class_name": row.class_name,
        "added": sorted(added),
        "removed": sorted(removed),
        "changed": sorted(changed),
        "affected_teachers": affected,
        "affected_students": students,
    }
    if added or removed or changed:
        new = {k: result[k] for k in ("added", "removed", "changed")}
        ctx.record(
            Event(
                "class_subjects.updated",
                "success",
                "class",
                row.class_id,
                year.school_id,
                new={"year": year.name, "class": row.class_name, **new},
            )
        )
    return result


def _remove_subject(ctx: Context, taught: ClassSubject, keep: bool) -> None:
    _leave_combinations(ctx, taught)
    used = ctx.db.scalar(
        select(TeacherAssignment.id).where(TeacherAssignment.class_subject_id == taught.id).limit(1)
    )
    if used or keep:
        taught.status = "inactive"  # the history of its teachers still refers to it
    else:
        ctx.db.delete(taught)
    ctx.db.flush()


def record_teaching(
    ctx: Context,
    action: str,
    assignment: TeacherAssignment,
    section: Section,
    year_class: YearClass,
    year: AcademicYear,
    person: str,
    subject: str | None,
) -> None:
    """Shown in the history of the teacher, the campus and the school."""
    values = {
        "year": year.name,
        "class": year_class.class_name,
        "section": section.name,
        "subject": subject,
        "starts_on": assignment.starts_on,
        "ends_on": assignment.ends_on,
    }
    ctx.record(
        Event(
            f"teaching.{action}",
            "success",
            "user",
            assignment.user_id,
            section.school_id,
            section.campus_id,
            old=values if action == "removed" else None,
            new=None if action == "removed" else values,
            person=person,
        )
    )


def _end_teaching(
    ctx: Context, year: AcademicYear, row: YearClass, taught: ClassSubject
) -> list[dict[str, Any]]:
    """End the present and coming work of the subject's teachers, and say whose it was."""
    now = today(ctx)
    found = ctx.db.execute(
        select(TeacherAssignment, Section)
        .join(Section, Section.id == TeacherAssignment.section_id)
        .where(
            TeacherAssignment.class_subject_id == taught.id,
            or_(TeacherAssignment.ends_on.is_(None), TeacherAssignment.ends_on >= now),
        )
    ).all()
    people = identity.get_users(ctx.db, {a.user_id for a, _ in found})
    affected = []
    for assignment, section in found:
        action = "ended"
        if assignment.starts_on >= now:
            ctx.db.delete(assignment)
            action = "removed"
        else:
            assignment.ends_on = min(now - timedelta(days=1), year.ends_on)
        ctx.db.flush()
        name = people[assignment.user_id].full_name
        record_teaching(ctx, action, assignment, section, row, year, name, taught.subject_name)
        affected.append(
            {
                "full_name": name,
                "section_name": section.name,
                "subject_name": taught.subject_name,
            }
        )
    return sorted(affected, key=lambda a: (a["full_name"], a["section_name"] or ""))


def _leave_combinations(ctx: Context, taught: ClassSubject) -> None:
    link = CombinationSubject
    using = list(
        ctx.db.scalars(
            select(Combination)
            .join(link, link.combination_id == Combination.id)
            .where(link.class_subject_id == taught.id)
        )
    )
    ctx.db.execute(delete(link).where(link.class_subject_id == taught.id))
    for combination in using:
        combination.version += 1
        left = select(link.class_subject_id).where(link.combination_id == combination.id)
        if ctx.db.scalar(left.limit(1)) is None:
            combination.status = "inactive"


def _result(ctx: Context, found: list[dict[str, Any]], preview: bool) -> dict[str, Any]:
    if preview:
        ctx.db.rollback()
    return {"saved": not preview, "changes": found}


def set_subjects(
    ctx: Context,
    year_id: UUID,
    class_id: UUID,
    version: int,
    subjects: Sequence[tuple[UUID, str]],
    preview: bool,
) -> dict[str, Any]:
    year = change_year(ctx, year_id)
    item = _changeable(ctx, year, class_id)
    row = _open_row(ctx, year, item, version)
    wanted = dict(subjects)
    if len(wanted) != len(subjects):
        raise invalid("subjects", "unknown")
    return _result(ctx, [_replace(ctx, year, row, wanted, preview)], preview)


def copy_subjects(
    ctx: Context, year_id: UUID, class_id: UUID, targets: Sequence[UUID], preview: bool
) -> dict[str, Any]:
    """Give other classes the same subjects as this one."""
    year = change_year(ctx, year_id)
    source = find_year_class(ctx, year, _changeable(ctx, year, class_id))
    taught = class_subjects(ctx, [source.id])[source.id] if source else []
    inactive = set(
        ctx.db.scalars(
            select(Subject.id).where(
                Subject.id.in_([s.subject_id for s in taught]), Subject.status != "active"
            )
        )
    )
    found = []
    for target in targets:
        if target == class_id:
            raise invalid("class_ids", "unknown")
        item = chosen_class(ctx, year.school_id, target, "class_ids")
        row = _open_row(ctx, year, item, None)
        has = {s.subject_id for s in class_subjects(ctx, [row.id])[row.id]}
        # An inactive subject is not offered for new use, but a class that has it keeps it.
        wanted = {
            s.subject_id: s.requirement
            for s in taught
            if s.subject_id not in inactive or s.subject_id in has
        }
        found.append(_replace(ctx, year, row, wanted, preview))
    return _result(ctx, found, preview)


# Combinations


def _choose(ctx: Context, year_class_id: UUID | None, ids: Collection[UUID]) -> list[ClassSubject]:
    """Subjects of this class only."""
    rows = [
        s
        for s in (class_subjects(ctx, [year_class_id])[year_class_id] if year_class_id else [])
        if s.id in ids
    ]
    if len(rows) != len(ids):
        raise invalid("class_subject_ids", "unknown")
    return rows


def _members(ctx: Context, combination_id: UUID) -> list[ClassSubject]:
    link = CombinationSubject
    return list(
        ctx.db.scalars(
            select(ClassSubject)
            .join(link, link.class_subject_id == ClassSubject.id)
            .where(link.combination_id == combination_id)
            .order_by(ClassSubject.subject_name, ClassSubject.id)
        )
    )


def _combination_values(row: Combination, members: Sequence[ClassSubject]) -> dict[str, Any]:
    return {
        "name": row.name,
        "subjects": [s.subject_name for s in members],
        "status": row.status,
    }


def _record_combination(
    ctx: Context,
    action: str,
    row: Combination,
    year: AcademicYear,
    class_name: str,
    *,
    old: Any = None,
    new: Any = None,
) -> None:
    place = {"year": year.name, "class": class_name}
    ctx.record(
        Event(
            f"combination.{action}",
            "success",
            "combination",
            row.id,
            year.school_id,
            old=old if new else {**place, **(old or {})},
            new={**place, **new} if new else None,
        )
    )


def _link(ctx: Context, row: Combination, members: Sequence[ClassSubject]) -> None:
    link = CombinationSubject
    ctx.db.execute(delete(link).where(link.combination_id == row.id))
    for subject in members:
        ctx.db.add(
            link(
                organization_id=row.organization_id,
                combination_id=row.id,
                class_subject_id=subject.id,
                year_class_id=row.year_class_id,
            )
        )
    ctx.db.flush()


def add_combination(
    ctx: Context, year_id: UUID, class_id: UUID, name: str, ids: Collection[UUID]
) -> dict[str, Any]:
    year = change_year(ctx, year_id)
    year_class = find_year_class(ctx, year, _changeable(ctx, year, class_id))
    members = _choose(ctx, year_class.id if year_class else None, ids)
    if year_class is None or not members:
        raise invalid("class_subject_ids", "required")
    row = Combination(
        id=uuid7(),
        organization_id=ctx.organization.id,
        year_class_id=year_class.id,
        name=name,
        status="active",
        version=1,
    )
    ctx.db.add(row)
    ctx.db.flush()
    _link(ctx, row, members)
    values = _combination_values(row, members)
    _record_combination(ctx, "created", row, year, year_class.class_name, new=values)
    return describe_combination(row, [s.id for s in members])


def _change_combination(
    ctx: Context, combination_id: UUID
) -> tuple[Combination, YearClass, AcademicYear]:
    query = (
        select(Combination, YearClass)
        .join(YearClass, YearClass.id == Combination.year_class_id)
        .where(Combination.id == combination_id)
    )
    found = ctx.db.execute(query).one_or_none()
    if found is None:
        raise not_found()
    year = change_year(ctx, found[1].year_id)
    found = ctx.db.execute(query).one_or_none()
    if found is None:  # deleted while this request waited
        raise not_found()
    return found[0], found[1], year


def update_combination(
    ctx: Context, combination_id: UUID, version: int, values: Mapping[str, Any]
) -> dict[str, Any]:
    row, year_class, year = _change_combination(ctx, combination_id)
    check_version(row, version)
    members = _members(ctx, row.id)
    before = _combination_values(row, members)
    if "class_subject_ids" in values:
        members = _choose(ctx, year_class.id, values["class_subject_ids"])
    row.name = values.get("name", row.name)
    if values.get("status") == "inactive" and row.status == "active":
        if taking := registry.students_using(ctx, "combination", row.id):
            raise conflict("in_use", item=row.name, students=str(taking))
    row.status = values.get("status", row.status)
    if row.status == "active" and not members:
        raise invalid("class_subject_ids", "required")
    _link(ctx, row, members)
    old, new = changes(before, _combination_values(row, members))
    if new:
        _record_combination(ctx, "updated", row, year, year_class.class_name, old=old, new=new)
    return describe_combination(row, [s.id for s in members])


def remove_combination(ctx: Context, combination_id: UUID) -> None:
    row, year_class, year = _change_combination(ctx, combination_id)
    old = _combination_values(row, _members(ctx, row.id))
    _link(ctx, row, [])
    ctx.db.delete(row)
    ctx.db.flush()
    _record_combination(ctx, "deleted", row, year, year_class.class_name, old=old)
