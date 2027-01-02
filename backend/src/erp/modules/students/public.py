"""What other modules may use from student records.

Whoever sees a name here may see that student in feature 003. The rules stay in `visibility`.
"""

from collections.abc import Collection
from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import ColumnElement, and_, exists, select

from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import SectionInfo
from erp.modules.access import public as access
from erp.modules.students import describe, rules, settings, visibility
from erp.modules.students.admitting import Child as NewChild
from erp.modules.students.admitting import Paper, Parent, admit, proposal
from erp.modules.students.families import (
    Child,
    FamilyContact,
    GuardianInfo,
    Reader,
    Rider,
    at_school,
    children_of,
    contact_notes,
    family_contacts,
    guardian_names,
    guardians_of,
    in_section,
    names,
    phone_ends,
    photograph,
    places_of,
    readers,
    riders,
)
from erp.modules.students.files import SPREADSHEET, download
from erp.modules.students.models import (
    Admission,
    ChosenSubject,
    Enrolment,
    Student,
    SubjectChoice,
)
from erp.modules.students.visibility import Seen, change, many, record, see

__all__ = [
    "SPREADSHEET",
    "Child",
    "FamilyContact",
    "GuardianInfo",
    "NewChild",
    "Paper",
    "Parent",
    "Person",
    "Reader",
    "Rider",
    "Seen",
    "Stay",
    "admit",
    "at_school",
    "change",
    "children_of",
    "chosen_subjects",
    "contact_notes",
    "contacts_of",
    "download",
    "family_contacts",
    "guardian_names",
    "guardians_of",
    "had_place",
    "in_section",
    "joined",
    "lock",
    "main_contacts",
    "many",
    "named",
    "names",
    "people_of",
    "phone_ends",
    "photograph",
    "place_of",
    "places_of",
    "present_students",
    "proposal",
    "readers",
    "record",
    "riders",
    "see",
    "stays",
]


@dataclass(frozen=True)
class Stay:
    """One place of a student in a section."""

    section_id: UUID
    student_id: UUID
    admission_id: UUID
    starts_on: date
    ends_on: date
    roll_number: int | None

    def covers(self, on: date) -> bool:
        return self.starts_on <= on <= self.ends_on


@dataclass(frozen=True)
class Person:
    id: UUID
    name: str
    photo: str | None
    contacts: bool
    number: str = ""  # of the admission


def stays(ctx: Context, section_ids: Collection[UUID], first: date, last: date) -> list[Stay]:
    """Places in the sections on any of the days."""
    row = Enrolment
    query = select(
        row.section_id,
        row.student_id,
        row.admission_id,
        row.starts_on,
        row.ends_on,
        row.roll_number,
    ).where(row.section_id.in_(section_ids), row.starts_on <= last, row.ends_on >= first)
    return [Stay(*found) for found in ctx.db.execute(query.order_by(row.starts_on))]


def people_of(ctx: Context, section: SectionInfo, found: Collection[Stay]) -> dict[UUID, Person]:
    """Those students of a section whom the person may see.

    Someone who may see every student of the campus also sees those who have since moved on. A
    teacher sees only the students of today.
    """
    scope = access.campus(section.school_id, section.campus_id)
    if ctx.grants.allows("student.view_all", scope):
        rows = ctx.db.execute(
            select(Student, Admission)
            .join(Admission, Admission.student_id == Student.id)
            .where(Admission.id.in_({s.admission_id for s in found}))
        ).all()
        seen = visibility.rights(ctx, [(student, admission) for student, admission in rows])
    else:
        seen = list(visibility.many(ctx, {s.student_id for s in found}).values())
    ordered = sorted(seen, key=lambda s: rules.search_form(s.name))
    return {
        s.student.id: Person(
            s.student.id, s.name, describe.photo(s.student) if s.latest else None, s.contacts
        )
        for s in ordered
    }


def named(ctx: Context, section: SectionInfo, student_ids: Collection[UUID]) -> dict[UUID, Person]:
    """Those of the students whom the person may see, as they were known in the section's year."""
    if not student_ids:
        return {}
    scope = access.campus(section.school_id, section.campus_id)
    if ctx.grants.allows("student.view_all", scope):
        rows = ctx.db.execute(
            select(Student, Admission)
            .join(Enrolment, Enrolment.student_id == Student.id)
            .join(Admission, Admission.id == Enrolment.admission_id)
            .where(Student.id.in_(student_ids), Enrolment.year_id == section.year.id)
            .order_by(Enrolment.starts_on)
        ).all()
        latest = {student.id: (student, admission) for student, admission in rows}
        seen = visibility.rights(ctx, list(latest.values()))
    else:
        seen = list(visibility.many(ctx, student_ids).values())
    ordered = sorted(seen, key=lambda s: rules.search_form(s.name))
    return {
        s.student.id: Person(s.student.id, s.name, None, s.contacts, s.admission.number)
        for s in ordered
    }


def chosen_subjects(
    ctx: Context, year_class_ids: Collection[UUID], student_ids: Collection[UUID]
) -> dict[tuple[UUID, UUID], set[UUID]]:
    """What students take besides the compulsory subjects. Keys are class and student."""
    row = SubjectChoice
    choices = ctx.db.scalars(
        select(row).where(row.year_class_id.in_(year_class_ids), row.student_id.in_(student_ids))
    ).all()
    combined = academics.combination_subjects(ctx, year_class_ids)
    found = {
        c.id: set(combined.get(c.combination_id, ())) if c.combination_id else set()
        for c in choices
    }
    chosen = select(ChosenSubject.choice_id, ChosenSubject.class_subject_id).where(
        ChosenSubject.choice_id.in_(found)
    )
    for choice_id, subject_id in ctx.db.execute(chosen):
        found[choice_id].add(subject_id)
    return {(c.year_class_id, c.student_id): found[c.id] for c in choices}


def main_contacts(ctx: Context, people: Collection[Person]) -> dict[UUID, dict[str, Any]]:
    """Main contacts of those whose contacts the person may see."""
    found, _ = describe.main_contacts(ctx, [p.id for p in people if p.contacts])
    return found


def had_place(student: Any, section: Any, on: Any) -> ColumnElement[bool]:
    """A condition for queries: the student has a place in the section on that date."""
    row = Enrolment
    return exists(
        select(row.id).where(
            and_(
                row.student_id == student,
                row.section_id == section,
                row.starts_on <= on,
                row.ends_on >= on,
            )
        )
    )


def present_students(
    ctx: Context, campus_id: UUID, on: date, section_ids: Collection[UUID]
) -> dict[UUID, tuple[Person, UUID]]:
    """Students of a campus with a place in one of the sections on a day, and that section."""
    row = Enrolment
    rows = ctx.db.execute(
        visibility.query(ctx)
        .add_columns(row.section_id)
        .join(row, row.admission_id == Admission.id)
        .where(
            Admission.campus_id == campus_id,
            row.section_id.in_(section_ids),
            row.starts_on <= on,
            row.ends_on >= on,
        )
    ).all()
    seen = visibility.rights(ctx, [(student, admission) for student, admission, _ in rows])
    return {
        s.student.id: (Person(s.student.id, s.name, None, s.contacts), section_id)
        for s, (_, _, section_id) in zip(seen, rows, strict=True)
    }


def joined(ctx: Context, student_ids: Collection[UUID], school_id: UUID) -> dict[UUID, date]:
    """The first day of the latest stay at a school."""
    rows = ctx.db.execute(
        select(Admission.student_id, Admission.joined_on).where(
            Admission.student_id.in_(student_ids),
            Admission.school_id == school_id,
            Admission.latest_in_school,
        )
    )
    return {student_id: on for student_id, on in rows}


def search_form(text: str) -> str:
    """The form in which names are compared."""
    return rules.search_form(text)


def phone(text: str) -> str | None:
    """A phone number in international form. None if it cannot be one."""
    return rules.phone(text)


def check_birth(born_on: date, today: date) -> None:
    rules.check_birth(born_on, today)


def asks_social_category(ctx: Context, school_id: UUID) -> bool:
    """Whether the school records this detail of its students."""
    return settings.of(ctx, school_id).social_category


def lock(ctx: Context, student_ids: Collection[UUID]) -> None:
    """Changes to these students wait for each other, always in the same order."""
    ctx.db.flush()
    query = select(Student.id).where(Student.id.in_(student_ids)).order_by(Student.id)
    ctx.db.execute(query.with_for_update())
    ctx.db.expire_all()


def place_of(ctx: Context, found: Collection[Seen]) -> dict[UUID, SectionInfo]:
    """The section of each student today, or the next one, or the last one of a former student."""
    now = academics.today(ctx)
    stays = {s.admission.id: s.student.id for s in found}
    rows = ctx.db.execute(
        select(Enrolment.admission_id, Enrolment.section_id, Enrolment.ends_on)
        .where(Enrolment.admission_id.in_(stays))
        .order_by(Enrolment.starts_on)
    ).all()
    chosen: dict[UUID, tuple[UUID, date]] = {}
    for admission_id, section_id, ends_on in rows:
        # The first place that has not ended, or else the last one of all.
        if admission_id not in chosen or chosen[admission_id][1] < now:
            chosen[admission_id] = (section_id, ends_on)
    sections = academics.sections(ctx, {section for section, _ in chosen.values()})
    return {stays[a]: sections[section] for a, (section, _) in chosen.items()}


def contacts_of(ctx: Context, found: Collection[Seen]) -> dict[UUID, dict[str, Any]]:
    """Main contacts of students whose contacts the person may see."""
    contacts, _ = describe.main_contacts(ctx, [s.student.id for s in found if s.contacts])
    return contacts
