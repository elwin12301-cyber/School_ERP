"""What the portal may use from student records (feature 007, research R3).

`Child` is a student as one guardian reaches them. Other modules answer families only for a `Child`,
and only the portal makes one, after checking the access of the guardian.
"""

from collections.abc import Collection
from dataclasses import dataclass
from datetime import date
from uuid import UUID

from sqlalchemy import func, select

from erp.adapters import storage
from erp.core.errors import not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import SectionInfo
from erp.modules.students import rules, visibility
from erp.modules.students.models import (
    Admission,
    Enrolment,
    Guardian,
    GuardianLink,
    RestrictedDetails,
    Student,
)
from erp.modules.students.visibility import Seen

HIDDEN = dict.fromkeys(("everyone", "birthday", "personal", "contacts", "restricted"), False)


@dataclass(frozen=True)
class Child:
    """Never make one outside `portal/reach.py`."""

    seen: Seen  # as staff without any permission would see the student
    guardian_id: UUID
    guardian_name: str
    fees: bool = False

    @property
    def student_id(self) -> UUID:
        return self.seen.student.id

    @property
    def school_id(self) -> UUID:
        return self.seen.admission.school_id

    @property
    def campus_id(self) -> UUID:
        return self.seen.admission.campus_id

    @property
    def name(self) -> str:
        return self.seen.name

    @property
    def last_day(self) -> date | None:
        return self.seen.admission.last_day

    @property
    def photo(self) -> str | None:
        return self.seen.student.photo_file_key


@dataclass(frozen=True)
class GuardianInfo:
    id: UUID
    student_id: UUID
    name: str
    relationship: str
    is_main: bool
    phone: bool  # whether a letter is possible


def children_of(ctx: Context, pairs: Collection[tuple[UUID, UUID]]) -> list[Child]:
    """Students who still have the guardian. Pairs are guardian and student."""
    if not pairs:
        return []
    rows = ctx.db.execute(
        select(Student, Admission, Guardian)
        .join(Admission, Admission.student_id == Student.id)
        .join(GuardianLink, GuardianLink.student_id == Student.id)
        .join(Guardian, Guardian.id == GuardianLink.guardian_id)
        .where(
            Admission.latest,
            Student.id.in_({student for _, student in pairs}),
            Guardian.id.in_({guardian for guardian, _ in pairs}),
        )
    ).all()
    found = [
        Child(Seen(student, admission, **HIDDEN), guardian.id, guardian.full_name)
        for student, admission, guardian in rows
        if (guardian.id, student.id) in set(pairs)
    ]
    return sorted(found, key=lambda c: rules.search_form(c.name))


def at_school(ctx: Context, student_ids: Collection[UUID], school_id: UUID) -> dict[UUID, Seen]:
    """Students by their latest stay at a school, also former ones, for work without a person.

    Gives names only. Use it where the permission for the whole school was checked, or where the
    answer of a payment provider is entered.
    """
    rows = ctx.db.execute(
        select(Student, Admission)
        .join(Admission, Admission.student_id == Student.id)
        .where(
            Student.id.in_(student_ids),
            Admission.school_id == school_id,
            Admission.latest_in_school,
        )
    )
    return {student.id: Seen(student, admission, **HIDDEN) for student, admission in rows}


@dataclass(frozen=True)
class FamilyContact:
    """One guardian of one student who has a place in a section."""

    guardian_id: UUID
    student_id: UUID
    section_id: UUID
    campus_id: UUID
    name: str
    student_name: str
    relationship: str
    phone: str | None
    email: str | None
    language: str | None
    is_main: bool


def family_contacts(
    ctx: Context,
    school_id: UUID,
    on: date,
    *,
    campus_ids: Collection[UUID] | None = None,
    section_ids: Collection[UUID] | None = None,
    student_ids: Collection[UUID] | None = None,
    guardian_ids: Collection[UUID] | None = None,
) -> list[FamilyContact]:
    """For messages to families. The caller has checked who may write to these places."""
    query = (
        select(Student, Enrolment.section_id, Admission.campus_id, GuardianLink, Guardian)
        .join(Admission, Admission.student_id == Student.id)
        .join(Enrolment, Enrolment.admission_id == Admission.id)
        .join(GuardianLink, GuardianLink.student_id == Student.id)
        .join(Guardian, Guardian.id == GuardianLink.guardian_id)
        .where(Admission.school_id == school_id, Enrolment.starts_on <= on, Enrolment.ends_on >= on)
        .order_by(GuardianLink.is_main.desc(), Student.id)
    )
    for column, wanted in (
        (Admission.campus_id, campus_ids),
        (Enrolment.section_id, section_ids),
        (Student.id, student_ids),
        (Guardian.id, guardian_ids),
    ):
        if wanted is not None:
            query = query.where(column.in_(wanted))
    return [
        FamilyContact(
            guardian.id,
            student.id,
            section_id,
            campus_id,
            guardian.full_name,
            student.full_name,
            link.relationship,
            guardian.phone,
            guardian.email,
            guardian.language,
            link.is_main,
        )
        for student, section_id, campus_id, link, guardian in ctx.db.execute(query)
    ]


def guardian_names(
    ctx: Context, guardian_ids: Collection[UUID]
) -> dict[UUID, tuple[str, str | None]]:
    """Name and phone, for the record of who was told."""
    query = select(Guardian.id, Guardian.full_name, Guardian.phone)
    rows = ctx.db.execute(query.where(Guardian.id.in_(guardian_ids)))
    return {i: (name, phone) for i, name, phone in rows}


@dataclass(frozen=True)
class Rider:
    """A student with a place today, for transport (feature 011). The caller checks who may see."""

    name: str
    school_id: UUID
    campus_id: UUID
    section_id: UUID
    class_id: UUID


def riders(ctx: Context, student_ids: Collection[UUID], on: date) -> dict[UUID, Rider]:
    """Those of the students who have a place on that day, or on a later one."""
    query = (
        select(Student.id, Student.full_name, Admission.school_id, Admission.campus_id,
               Enrolment.section_id, Enrolment.starts_on)
        .join(Admission, Admission.student_id == Student.id)
        .join(Enrolment, Enrolment.admission_id == Admission.id)
        .where(Student.id.in_(student_ids), Enrolment.ends_on >= on)
        .order_by(Enrolment.starts_on.desc())
    )  # fmt: skip
    rows = ctx.db.execute(query).all()
    sections = academics.sections(ctx, {r.section_id for r in rows})
    return {
        r.id: Rider(r.full_name, r.school_id, r.campus_id, r.section_id,
                    sections[r.section_id].class_id)
        for r in rows
    }  # fmt: skip


@dataclass(frozen=True)
class Reader:
    """A student as the library knows a borrower."""

    name: str
    number: str  # admission number
    campus_id: UUID
    here: bool  # has a place today or later


def readers(
    ctx: Context,
    school_id: UUID,
    on: date,
    *,
    ids: Collection[UUID] | None = None,
    campus_id: UUID | None = None,
    text: str | None = None,
) -> dict[UUID, Reader]:
    """Names and numbers only; the caller checks who may ask."""
    if ids is not None and not ids:
        return {}
    placed = (
        select(Enrolment.id)
        .where(Enrolment.admission_id == Admission.id, Enrolment.ends_on >= on)
        .exists()
    )
    query = (
        select(Student.id, Student.full_name, Admission.number, Admission.campus_id,
               placed.label("here"))
        .join(Admission, Admission.student_id == Student.id)
        .where(Admission.school_id == school_id)
        .order_by(Admission.joined_on)
    )  # fmt: skip
    if ids is not None:
        query = query.where(Student.id.in_(ids))
    if campus_id is not None:
        query = query.where(Admission.campus_id == campus_id)
    if text is not None:
        form = rules.search_form(text)
        query = query.where(
            placed,
            Student.search_name.contains(form, autoescape=True)
            | (func.lower(Admission.number) == text.strip().lower()),
        ).limit(30)
    return {r.id: Reader(r.full_name, r.number, r.campus_id, r.here) for r in ctx.db.execute(query)}


def names(ctx: Context, student_ids: Collection[UUID]) -> dict[UUID, str]:
    query = select(Student.id, Student.full_name).where(Student.id.in_(student_ids))
    return {i: name for i, name in ctx.db.execute(query)}


def photograph(ctx: Context, child: Child) -> bytes:
    if not child.photo:
        raise not_found()
    return storage.read(ctx.organization.id, child.photo)


def places_of(ctx: Context, child: Child, first: date, last: date) -> list[tuple[date, date, UUID]]:
    """First day, last day and section of each place of a child at the school, oldest first."""
    row = Enrolment
    query = select(row.starts_on, row.ends_on, row.section_id).where(
        row.student_id == child.student_id,
        row.school_id == child.school_id,
        row.starts_on <= last,
        row.ends_on >= first,
    )
    return [(a, b, section) for a, b, section in ctx.db.execute(query.order_by(row.starts_on))]


# For staff who give access


def guardians_of(ctx: Context, found: Collection[Seen]) -> dict[UUID, list[GuardianInfo]]:
    """Guardians of students whose contacts the person may see, the main contact first."""
    result: dict[UUID, list[GuardianInfo]] = {s.student.id: [] for s in found if s.contacts}
    rows = ctx.db.execute(
        select(GuardianLink, Guardian)
        .join(Guardian, Guardian.id == GuardianLink.guardian_id)
        .where(GuardianLink.student_id.in_(result))
        .order_by(GuardianLink.is_main.desc(), GuardianLink.created_at, GuardianLink.id)
    )
    for link, guardian in rows:
        result[link.student_id].append(
            GuardianInfo(
                guardian.id,
                link.student_id,
                guardian.full_name,
                link.relationship,
                link.is_main,
                bool(guardian.phone),
            )
        )
    return result


def contact_notes(ctx: Context, student_ids: Collection[UUID]) -> set[UUID]:
    """Students with a restricted note on contact. Only that there is one, not what it says."""
    row = RestrictedDetails
    query = select(row.student_id).where(
        row.student_id.in_(student_ids), row.contact_note.is_not(None), row.contact_note != ""
    )
    return set(ctx.db.scalars(query))


def in_section(ctx: Context, section: SectionInfo) -> list[Seen]:
    """Students in a section today whom the person may see, by name."""
    now = academics.today(ctx)
    rows = ctx.db.execute(
        visibility.query(ctx)
        .join(Enrolment, Enrolment.admission_id == Admission.id)
        .where(
            Enrolment.section_id == section.id, Enrolment.starts_on <= now, Enrolment.ends_on >= now
        )
    ).all()
    seen = visibility.rights(ctx, [(student, admission) for student, admission in rows])
    return sorted(seen, key=lambda s: rules.search_form(s.name))


def phone_ends(ctx: Context, guardian_id: UUID, digits: str) -> bool:
    phone = ctx.db.scalar(select(Guardian.phone).where(Guardian.id == guardian_id))
    return bool(phone) and rules.digits(phone or "")[-4:] == digits
