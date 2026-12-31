"""What student records may use from academics."""

from collections.abc import Collection
from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import or_, select

from erp.core.errors import conflict, not_found
from erp.core.request_context import Context
from erp.modules.academics import rules
from erp.modules.academics.class_setup import offered
from erp.modules.academics.models import (
    AcademicYear,
    ClassSubject,
    Combination,
    CombinationSubject,
    SchoolClass,
    Section,
    TeacherAssignment,
    YearClass,
)
from erp.modules.academics.registry import Answers, register
from erp.modules.academics.scope import lock, today
from erp.modules.academics.teaching import available
from erp.modules.access import public as access
from erp.modules.identity import public as identity

__all__ = [
    "Answers",
    "SectionInfo",
    "SubjectsInfo",
    "Work",
    "YearInfo",
    "change_section",
    "change_year",
    "class_ids",
    "class_teachers",
    "classes_of",
    "combinations_with",
    "find_year",
    "lock",
    "own_work",
    "register",
    "section_ids",
    "sections",
    "subjects",
    "today",
    "years_of",
]


@dataclass(frozen=True)
class YearInfo:
    id: UUID
    school_id: UUID
    name: str
    starts_on: date
    ends_on: date
    status: str


@dataclass(frozen=True)
class SectionInfo:
    id: UUID
    school_id: UUID
    campus_id: UUID
    year: YearInfo
    class_id: UUID
    board_id: UUID
    year_class_id: UUID
    class_name: str
    board_name: str
    position: int
    name: str | None
    capacity: int | None
    active: bool

    @property
    def label(self) -> str:
        return f"{self.class_name} {self.name}" if self.name else self.class_name


@dataclass(frozen=True)
class Work:
    """One piece of the signed-in person's teaching that has effect today."""

    section_id: UUID
    class_teacher: bool
    optional_subject: UUID | None  # reaches only the students who take it


@dataclass(frozen=True)
class SubjectsInfo:
    """What a class offers in one year. Items are (id, name)."""

    compulsory: list[tuple[UUID, str]]
    optional: list[tuple[UUID, str]]
    combinations: list[tuple[UUID, str]]
    combination_subjects: dict[UUID, set[UUID]]

    @property
    def has_choice(self) -> bool:
        return bool(self.optional or self.combinations)


def _year(row: AcademicYear) -> YearInfo:
    return YearInfo(row.id, row.school_id, row.name, row.starts_on, row.ends_on, row.status)


def find_year(ctx: Context, year_id: UUID) -> YearInfo:
    """Any year of the organization. The caller decides whether the person may see it."""
    row = ctx.db.scalars(select(AcademicYear).where(AcademicYear.id == year_id)).one_or_none()
    if row is None:
        raise not_found()
    return _year(row)


def years_of(ctx: Context, school_id: UUID) -> list[YearInfo]:
    query = select(AcademicYear).where(AcademicYear.school_id == school_id)
    return [_year(y) for y in ctx.db.scalars(query.order_by(AcademicYear.starts_on))]


def _query() -> Any:
    return (
        select(Section, YearClass, AcademicYear, SchoolClass.board_id)
        .join(YearClass, YearClass.id == Section.year_class_id)
        .join(AcademicYear, AcademicYear.id == YearClass.year_id)
        .join(SchoolClass, SchoolClass.id == YearClass.class_id)
    )


def _section(
    row: Section, year_class: YearClass, year: AcademicYear, board_id: UUID
) -> SectionInfo:
    return SectionInfo(
        id=row.id,
        school_id=row.school_id,
        campus_id=row.campus_id,
        year=_year(year),
        class_id=year_class.class_id,
        board_id=board_id,
        year_class_id=year_class.id,
        class_name=year_class.class_name,
        board_name=year_class.board_name,
        position=year_class.position,
        name=row.name,
        capacity=row.capacity,
        active=row.status == "active",
    )


def sections(ctx: Context, ids: Collection[UUID]) -> dict[UUID, SectionInfo]:
    if not ids:
        return {}
    rows = ctx.db.execute(_query().where(Section.id.in_(ids)))
    return {row[0].id: _section(*row) for row in rows}


def section_ids(
    ctx: Context, year_id: UUID | None = None, class_id: UUID | None = None
) -> dict[UUID, SectionInfo]:
    """Sections of a year or class, in the usual order."""
    query = _query().order_by(YearClass.position, YearClass.class_name, Section.name)
    if year_id:
        query = query.where(YearClass.year_id == year_id)
    if class_id:
        query = query.where(YearClass.class_id == class_id)
    return {row[0].id: _section(*row) for row in ctx.db.execute(query)}


def _open(ctx: Context, school_id: UUID, year_id: UUID) -> YearInfo:
    """Lock the academic setup of the school, so that the year cannot close meanwhile."""
    if school_id not in ctx.grants.hierarchy.active_schools:
        raise conflict("school_suspended")
    lock(ctx, school_id)
    year = find_year(ctx, year_id)
    rules.check_status("edit", year.status)
    return year


def change_year(ctx: Context, year_id: UUID) -> YearInfo:
    """A year whose student records may change. The caller has checked the permission."""
    year = find_year(ctx, year_id)
    return _open(ctx, year.school_id, year_id)


def change_section(ctx: Context, section_id: UUID, code: str) -> SectionInfo:
    """A section where this person may use `code`, in an open year, with the school locked."""
    found = sections(ctx, [section_id]).get(section_id)
    if found is None:
        raise not_found()
    scope = access.campus(found.school_id, found.campus_id)
    if not ctx.grants.allows(code, scope):
        if ctx.grants.allows("academic.view", scope):
            raise access.denied(code, scope)
        raise not_found()
    if found.campus_id not in ctx.grants.hierarchy.active_campuses:
        raise conflict("status_conflict")
    _open(ctx, found.school_id, found.year.id)
    return sections(ctx, [section_id])[section_id]


def own_work(ctx: Context) -> list[Work]:
    """The signed-in person's assignments that have effect today (feature 002, FR-016)."""
    now, row = today(ctx), TeacherAssignment
    found = ctx.db.execute(
        select(row, Section, ClassSubject.requirement)
        .join(Section, Section.id == row.section_id)
        .join(YearClass, YearClass.id == Section.year_class_id)
        .join(AcademicYear, AcademicYear.id == YearClass.year_id)
        .outerjoin(ClassSubject, ClassSubject.id == row.class_subject_id)
        .where(
            row.user_id == ctx.user.id,
            AcademicYear.status == "current",
            Section.status == "active",
            row.starts_on <= now,
            or_(row.ends_on.is_(None), row.ends_on >= now),
        )
    )
    return [
        Work(
            section.id,
            assignment.class_subject_id is None,
            assignment.class_subject_id if requirement == "optional" else None,
        )
        for assignment, section, requirement in found
        if ctx.grants.allows("student.view", access.campus(section.school_id, section.campus_id))
    ]


def class_teachers(
    ctx: Context, found: Collection[SectionInfo], on: date
) -> dict[UUID, tuple[UUID, str]]:
    """Whoever is class teacher on a day, if their account and role still allow it."""
    row = TeacherAssignment
    rows = ctx.db.execute(
        select(row.section_id, row.user_id).where(
            row.section_id.in_([s.id for s in found]),
            row.class_subject_id.is_(None),
            row.starts_on <= on,
            or_(row.ends_on.is_(None), row.ends_on >= on),
        )
    ).all()
    places = {s.id: (s.school_id, s.campus_id) for s in found}
    able = {p: available(ctx, *p) for p in {places[section] for section, _ in rows}}
    names = identity.get_users(ctx.db, {user for _, user in rows})
    return {
        section: (user, names[user].full_name)
        for section, user in rows
        if user in able[places[section]]
    }


def classes_of(ctx: Context, year: YearInfo) -> list[tuple[UUID, str]]:
    """Classes that a year offers, in order, with the names they have in it."""
    row = ctx.db.get_one(AcademicYear, year.id)
    return [(c.class_id, c.class_name) for c, _ in offered(ctx, row)]


def class_ids(ctx: Context, school_id: UUID) -> set[UUID]:
    return set(ctx.db.scalars(select(SchoolClass.id).where(SchoolClass.school_id == school_id)))


def combinations_with(ctx: Context, class_subject_id: UUID) -> set[UUID]:
    link = CombinationSubject
    query = select(link.combination_id).where(link.class_subject_id == class_subject_id)
    return set(ctx.db.scalars(query))


def subjects(ctx: Context, year_class_ids: Collection[UUID]) -> dict[UUID, SubjectsInfo]:
    result = {i: SubjectsInfo([], [], [], {}) for i in year_class_ids}
    taught = select(ClassSubject).where(
        ClassSubject.year_class_id.in_(year_class_ids), ClassSubject.status == "active"
    )
    for s in ctx.db.scalars(taught.order_by(ClassSubject.subject_name)):
        info = result[s.year_class_id]
        kind = info.compulsory if s.requirement == "compulsory" else info.optional
        kind.append((s.id, s.subject_name))
    offered = select(Combination).where(
        Combination.year_class_id.in_(year_class_ids), Combination.status == "active"
    )
    for c in ctx.db.scalars(offered.order_by(Combination.name)):
        result[c.year_class_id].combinations.append((c.id, c.name))
        result[c.year_class_id].combination_subjects[c.id] = set()
    members = select(CombinationSubject).where(CombinationSubject.year_class_id.in_(year_class_ids))
    for m in ctx.db.scalars(members):
        found = result[m.year_class_id].combination_subjects
        if m.combination_id in found:
            found[m.combination_id].add(m.class_subject_id)
    return result
