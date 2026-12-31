"""What attendance may use from student records.

Whoever sees a name here may see that student in feature 003. The rules stay in `visibility`.
"""

from collections.abc import Collection
from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import ColumnElement, and_, exists, select

from erp.core.request_context import Context
from erp.modules.academics.public import SectionInfo
from erp.modules.access import public as access
from erp.modules.students import describe, rules, visibility
from erp.modules.students.files import SPREADSHEET, download
from erp.modules.students.models import Admission, Enrolment, Student
from erp.modules.students.visibility import Seen, change, record, see

__all__ = [
    "SPREADSHEET",
    "Person",
    "Seen",
    "Stay",
    "change",
    "download",
    "had_place",
    "main_contacts",
    "people_of",
    "present_students",
    "record",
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
