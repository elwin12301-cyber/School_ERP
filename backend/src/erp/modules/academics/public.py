"""What other modules may use from academics."""

from collections.abc import Collection
from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session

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
    Subject,
    TeacherAssignment,
    Term,
    YearClass,
)
from erp.modules.academics.registry import Answers, register
from erp.modules.academics.scope import lock, today
from erp.modules.academics.teaching import available
from erp.modules.access import public as access
from erp.modules.identity import public as identity

__all__ = [
    "Answers",
    "ClassInfo",
    "SectionInfo",
    "SubjectInfo",
    "SubjectsInfo",
    "TermInfo",
    "Work",
    "YearInfo",
    "change_section",
    "change_year",
    "class_ids",
    "class_names",
    "class_subjects",
    "class_teachers",
    "classes_of",
    "combination_subjects",
    "combinations_with",
    "end_teaching",
    "find_year",
    "lock",
    "own_work",
    "register",
    "section_ids",
    "sections",
    "subject_teachers",
    "subjects",
    "teachers_of",
    "terms_of",
    "today",
    "year_classes",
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
    class_subject_id: UUID | None = None  # none for a class teacher


@dataclass(frozen=True)
class TermInfo:
    id: UUID
    name: str
    starts_on: date
    ends_on: date


@dataclass(frozen=True)
class ClassInfo:
    """A class as one year offers it."""

    id: UUID  # of the class in this year
    class_id: UUID
    name: str


@dataclass(frozen=True)
class SubjectInfo:
    id: UUID  # of the subject in this class and year
    year_class_id: UUID
    subject_id: UUID
    name: str
    compulsory: bool
    active: bool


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


def years_ended(db: Session, school_id: UUID, before: date) -> set[UUID]:
    """Academic years of a school that were over before a day."""
    query = select(AcademicYear.id).where(
        AcademicYear.school_id == school_id, AcademicYear.ends_on < before
    )
    return set(db.scalars(query))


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


def _open(ctx: Context, school_id: UUID, year_id: UUID, shared: bool = False) -> YearInfo:
    """Lock the academic setup of the school, so that the year cannot close meanwhile."""
    if school_id not in ctx.grants.hierarchy.active_schools:
        raise conflict("school_suspended")
    lock(ctx, school_id, shared=shared)
    year = find_year(ctx, year_id)
    rules.check_status("edit", year.status)
    return year


def change_year(ctx: Context, year_id: UUID) -> YearInfo:
    """A year whose student records may change. The caller has checked the permission."""
    year = find_year(ctx, year_id)
    return _open(ctx, year.school_id, year_id)


def change_section(
    ctx: Context, section_id: UUID, code: str, *, shared: bool = False
) -> SectionInfo:
    """A section where this person may use `code`, in an open year, with the school locked."""
    found = sections(ctx, [section_id]).get(section_id)
    if found is None:
        raise not_found()
    scope = access.campus(found.school_id, found.campus_id)
    if not ctx.grants.allows(code, scope):
        if ctx.grants.allows("academic.view", scope):
            raise access.denied(code, scope)
        raise not_found()
    if found.school_id not in ctx.grants.hierarchy.active_schools:
        raise conflict("school_suspended")
    if found.campus_id not in ctx.grants.hierarchy.active_campuses:
        raise conflict("status_conflict")
    _open(ctx, found.school_id, found.year.id, shared)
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
            assignment.class_subject_id,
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


def subject_teachers(
    ctx: Context, section_ids: Collection[UUID], on: date
) -> dict[tuple[UUID, UUID], str]:
    """Names of whoever teaches a subject in a section on a day. Keys are section and subject."""
    row = TeacherAssignment
    rows = ctx.db.execute(
        select(row.section_id, row.class_subject_id, row.user_id).where(
            row.section_id.in_(section_ids),
            row.class_subject_id.is_not(None),
            row.starts_on <= on,
            or_(row.ends_on.is_(None), row.ends_on >= on),
        )
    ).all()
    people = identity.get_users(ctx.db, {user for _, _, user in rows})
    found: dict[tuple[UUID, UUID], list[str]] = {}
    for section, subject, user in rows:
        if subject is None:
            continue
        found.setdefault((section, subject), []).append(people[user].full_name)
    return {key: ", ".join(sorted(names)) for key, names in found.items()}


def teachers_of(ctx: Context, section: SectionInfo, on: date) -> dict[UUID, list[str]]:
    """Who teaches in a section on a day, and what: "Class teacher" or names of subjects."""
    row = TeacherAssignment
    rows = ctx.db.execute(
        select(row.user_id, Subject.name)
        .outerjoin(ClassSubject, ClassSubject.id == row.class_subject_id)
        .outerjoin(Subject, Subject.id == ClassSubject.subject_id)
        .where(
            row.section_id == section.id,
            row.starts_on <= on,
            or_(row.ends_on.is_(None), row.ends_on >= on),
        )
        .order_by(Subject.name.nulls_first())
    )
    found: dict[UUID, list[str]] = {}
    for user, subject in rows:
        found.setdefault(user, []).append(subject or "Class teacher")
    return found


def terms_of(ctx: Context, year_id: UUID) -> list[TermInfo]:
    query = select(Term).where(Term.year_id == year_id).order_by(Term.starts_on)
    return [TermInfo(t.id, t.name, t.starts_on, t.ends_on) for t in ctx.db.scalars(query)]


def year_classes(ctx: Context, year_id: UUID) -> list[ClassInfo]:
    row = YearClass
    query = select(row).where(row.year_id == year_id).order_by(row.position, row.class_name)
    return [ClassInfo(c.id, c.class_id, c.class_name) for c in ctx.db.scalars(query)]


def class_subjects(ctx: Context, year_class_ids: Collection[UUID]) -> list[SubjectInfo]:
    """Every subject of the classes, also those no longer offered, by name."""
    row = ClassSubject
    query = select(row).where(row.year_class_id.in_(year_class_ids)).order_by(row.subject_name)
    return [
        SubjectInfo(
            c.id,
            c.year_class_id,
            c.subject_id,
            c.subject_name,
            c.requirement == "compulsory",
            c.status == "active",
        )
        for c in ctx.db.scalars(query)
    ]


def combination_subjects(ctx: Context, year_class_ids: Collection[UUID]) -> dict[UUID, set[UUID]]:
    """Subjects of each combination, also of those no longer offered."""
    link = CombinationSubject
    query = select(link).where(link.year_class_id.in_(year_class_ids))
    found: dict[UUID, set[UUID]] = {}
    for row in ctx.db.scalars(query):
        found.setdefault(row.combination_id, set()).add(row.class_subject_id)
    return found


def classes_of(ctx: Context, year: YearInfo) -> list[tuple[UUID, str]]:
    """Classes that a year offers, in order, with the names they have in it."""
    row = ctx.db.get_one(AcademicYear, year.id)
    return [(c.class_id, c.class_name) for c, _ in offered(ctx, row)]


def class_ids(ctx: Context, school_id: UUID) -> set[UUID]:
    return set(ctx.db.scalars(select(SchoolClass.id).where(SchoolClass.school_id == school_id)))


def class_names(ctx: Context, school_id: UUID, *, active: bool = False) -> dict[UUID, str]:
    query = select(SchoolClass.id, SchoolClass.name).where(SchoolClass.school_id == school_id)
    if active:
        query = query.where(SchoolClass.status == "active")
    return {id_: name for id_, name in ctx.db.execute(query.order_by(SchoolClass.position))}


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


def classes_taught(ctx: Context, user_ids: Collection[UUID], on: date) -> dict[UUID, list[str]]:
    """The classes and sections each of these people teaches on a day, for arranging cover."""
    if not user_ids:
        return {}
    query = select(TeacherAssignment.user_id, TeacherAssignment.section_id).where(
        TeacherAssignment.user_id.in_(user_ids),
        TeacherAssignment.starts_on <= on,
        or_(TeacherAssignment.ends_on.is_(None), TeacherAssignment.ends_on >= on),
    )
    rows = ctx.db.execute(query).tuples().all()
    found = sections(ctx, {section for _, section in rows})
    result: dict[UUID, set[str]] = {}
    for user_id, section_id in rows:
        section = found[section_id]
        if section.active and section.year.starts_on <= on <= section.year.ends_on:
            result.setdefault(user_id, set()).add(section.label)
    return {user_id: sorted(labels) for user_id, labels in result.items()}


def end_teaching(db: Session, user_id: UUID, last_day: date) -> None:
    """End what a person teaches after their last day. Classes then show as without a teacher."""
    row = TeacherAssignment
    db.execute(delete(row).where(row.user_id == user_id, row.starts_on > last_day))
    db.execute(
        update(row)
        .where(row.user_id == user_id, or_(row.ends_on.is_(None), row.ends_on > last_day))
        .values(ends_on=last_day)
    )
