"""Next year's setup, copied from an earlier year (Story 5).

Everything happens in one transaction: a failure leaves nothing behind, and a preview is the same
work undone (research R8, R11).
"""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import or_, select

from erp.core.errors import invalid
from erp.core.request_context import Context
from erp.modules.academics import years
from erp.modules.academics.class_setup import class_subjects, new_year_class, offered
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
from erp.modules.academics.scope import change_school, view_year
from erp.modules.academics.sections import DETAILS, new_section
from erp.modules.academics.teaching import available
from erp.modules.access import public as access
from erp.modules.identity import public as identity

COUNTS = ("classes", "class_subjects", "combinations", "sections", "teachers")
NEEDS = {"sections": "section.manage", "teachers": "teaching.assign"}


@dataclass
class Copy:
    """What has been copied so far. Each map leads from an old id to the new row."""

    source: AcademicYear
    year: AcademicYear
    counts: dict[str, int] = field(default_factory=lambda: dict.fromkeys(COUNTS, 0))
    classes: dict[UUID, YearClass] = field(default_factory=dict)
    subjects: dict[UUID, ClassSubject] = field(default_factory=dict)
    sections: dict[UUID, Section] = field(default_factory=dict)
    left_out: dict[tuple[str, UUID], dict[str, str]] = field(default_factory=dict)

    def leave_out(self, kind: str, id_: UUID, name: str, reason: str) -> None:
        """Once for each item, however many classes used it."""
        self.left_out[kind, id_] = {"kind": kind, "name": name, "reason": reason}


def _copy_classes(ctx: Context, copy: Copy) -> None:
    rows = offered(ctx, copy.source)
    today = {
        item.id: (item, board)
        for item, board in ctx.db.execute(
            select(SchoolClass, SchoolBoard.name)
            .join(SchoolBoard, SchoolBoard.id == SchoolClass.board_id)
            .where(SchoolClass.id.in_([row.class_id for row, _ in rows]))
        )
    }
    for row, version in rows:
        item, board = today[row.class_id]
        if item.status != "active":
            copy.leave_out("class", item.id, item.name, "inactive")
            continue
        copy.counts["classes"] += 1
        if version:  # a class that was never used has no row, and needs none in the new year
            copy.classes[row.id] = new_year_class(copy.year, item, board)
    ctx.db.add_all(copy.classes.values())
    ctx.db.flush()


def _copy_subjects(ctx: Context, copy: Copy) -> None:
    taught = [s for rows in class_subjects(ctx, copy.classes).values() for s in rows]
    query = select(Subject).where(Subject.id.in_({s.subject_id for s in taught}))
    today = {s.id: s for s in ctx.db.scalars(query)}
    for old in taught:
        subject = today[old.subject_id]
        if subject.status != "active":
            copy.leave_out("subject", subject.id, subject.name, "inactive")
            continue
        copy.subjects[old.id] = ClassSubject(
            id=uuid7(),
            organization_id=ctx.organization.id,
            school_id=copy.year.school_id,
            year_class_id=copy.classes[old.year_class_id].id,
            subject_id=subject.id,
            subject_name=subject.name,
            subject_code=subject.code,
            requirement=old.requirement,
            status="active",
        )
    ctx.db.add_all(copy.subjects.values())
    ctx.db.flush()
    copy.counts["class_subjects"] = len(copy.subjects)


def _copy_combinations(ctx: Context, copy: Copy) -> None:
    link = CombinationSubject
    members: dict[UUID, list[ClassSubject]] = {}
    for combination_id, class_subject_id in ctx.db.execute(
        select(link.combination_id, link.class_subject_id).where(
            link.year_class_id.in_(copy.classes)
        )
    ):
        if class_subject_id in copy.subjects:
            members.setdefault(combination_id, []).append(copy.subjects[class_subject_id])
    links = []
    for old in ctx.db.scalars(
        select(Combination).where(Combination.year_class_id.in_(copy.classes))
    ).all():
        year_class = copy.classes[old.year_class_id]
        if old.status != "active" or old.id not in members:
            name = f"{year_class.class_name}: {old.name}"
            copy.leave_out("combination", old.id, name, "inactive")
            continue
        new = Combination(
            id=uuid7(),
            organization_id=ctx.organization.id,
            year_class_id=year_class.id,
            name=old.name,
            status="active",
            version=1,
        )
        ctx.db.add(new)
        links += [
            link(
                organization_id=ctx.organization.id,
                combination_id=new.id,
                class_subject_id=subject.id,
                year_class_id=year_class.id,
            )
            for subject in members[old.id]
        ]
        copy.counts["combinations"] += 1
    ctx.db.flush()
    ctx.db.add_all(links)
    ctx.db.flush()


def _copy_sections(ctx: Context, copy: Copy) -> None:
    query = select(Section).where(Section.year_class_id.in_(copy.classes))
    for old in ctx.db.scalars(query.order_by(Section.name)).all():
        year_class = copy.classes[old.year_class_id]
        name = " ".join(filter(None, (year_class.class_name, old.name)))
        if old.status != "active":
            copy.leave_out("section", old.id, name, "inactive")
        elif old.campus_id not in ctx.grants.hierarchy.active_campuses:
            copy.leave_out("section", old.id, name, "campus_inactive")
        else:
            details = {f: getattr(old, f) for f in DETAILS}
            copy.sections[old.id] = new_section(ctx, year_class, old.campus_id, details)
    ctx.db.add_all(copy.sections.values())
    ctx.db.flush()
    copy.counts["sections"] = len(copy.sections)


def _copy_teachers(ctx: Context, copy: Copy) -> None:
    """Work that lasted until the end of the year goes on from the first day of the new one."""
    row = TeacherAssignment
    found = ctx.db.scalars(
        select(row).where(
            row.section_id.in_(copy.sections),
            or_(row.class_subject_id.is_(None), row.class_subject_id.in_(copy.subjects)),
            or_(row.ends_on.is_(None), row.ends_on >= copy.source.ends_on),
        )
    ).all()
    campuses = {s.campus_id for s in copy.sections.values()}
    able = {c: available(ctx, copy.year.school_id, c) for c in campuses}
    people = identity.get_users(ctx.db, {r.user_id for r in found})
    for old in found:
        section = copy.sections[old.section_id]
        if old.user_id not in able[section.campus_id]:
            name = people[old.user_id].full_name
            copy.leave_out("teacher", old.user_id, name, "staff_not_available")
            continue
        ctx.db.add(
            TeacherAssignment(
                id=uuid7(),
                organization_id=ctx.organization.id,
                year_class_id=section.year_class_id,
                section_id=section.id,
                user_id=old.user_id,
                class_subject_id=copy.subjects[old.class_subject_id].id
                if old.class_subject_id
                else None,
                starts_on=copy.year.starts_on,
            )
        )
        copy.counts["teachers"] += 1
    ctx.db.flush()


def copy_year(
    ctx: Context,
    year_id: UUID,
    values: Mapping[str, Any],
    terms: Sequence[Mapping[str, Any]],
    include: Collection[str],
    preview: bool,
) -> dict[str, Any]:
    school_id = view_year(ctx, year_id).school_id
    for part, code in NEEDS.items():
        if part in include:
            access.require(ctx.grants, code, access.school(school_id))
    change_school(ctx, school_id)
    if "teachers" in include and "sections" not in include:
        raise invalid("include", "needs_sections")
    source = view_year(ctx, year_id)
    copy = Copy(source, years.add(ctx, school_id, values, terms))
    _copy_classes(ctx, copy)
    if "class_subjects" in include:
        _copy_subjects(ctx, copy)
        _copy_combinations(ctx, copy)
    if "sections" in include:
        _copy_sections(ctx, copy)
    if "teachers" in include:
        _copy_teachers(ctx, copy)
    result = {**copy.counts, "left_out": list(copy.left_out.values())}
    if preview:
        ctx.db.rollback()
        return {"year": None, **result}
    summary = {k: str(v) for k, v in values.items()}
    years.record(ctx, "copied", copy.year, new={**summary, "from": source.name, **copy.counts})
    return {"year": years.describe(ctx, copy.year), **result}
