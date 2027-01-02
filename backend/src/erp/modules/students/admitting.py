"""Making a student from an application that was accepted (admissions, research R3).

The rules of feature 003 for duplicates, numbers, places and readmission apply, because the
student is made through the same functions as one that is typed in.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import select

from erp.adapters import storage
from erp.core.errors import invalid
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.students import (
    admissions,
    guardians,
    people,
    places,
    settings,
    visibility,
)
from erp.modules.students import schemas as s
from erp.modules.students.models import Guardian, RestrictedDetails, StudentDocument


@dataclass(frozen=True)
class Parent:
    name: str
    relationship: str
    phone: str
    email: str | None
    address: str | None
    occupation: str | None
    is_main: bool
    known_id: UUID | None = None  # a guardian of the school whom staff say is this person


@dataclass(frozen=True)
class Paper:
    name: str
    data: bytes
    media_type: str


@dataclass(frozen=True)
class Child:
    full_name: str
    born_on: date
    gender: str
    address: str | None
    mother_tongue: str | None
    nationality: str | None
    previous_school: str | None
    social_category: str | None


def _cut(text: str | None, length: int) -> str | None:
    """An application allows longer texts than some fields of a student record."""
    return text[:length].strip() or None if text else None


def proposal(
    ctx: Context, school_id: UUID, full_name: str, born_on: date, phones: Sequence[str]
) -> dict[str, Any]:
    """Who may already be known: former students, guardians by phone, and the next number."""
    settings.view_school(ctx, school_id, "student.manage")
    same = visibility.many(ctx, people._same(ctx, full_name, born_on))
    found = []
    for position, phone in enumerate(phones):
        query = select(Guardian).where(Guardian.phone == phone).order_by(Guardian.id)
        for row in ctx.db.scalars(query):
            children = visibility.many(ctx, guardians._children(ctx, row.id))
            if any(
                c.contacts and ctx.grants.allows("student.manage", c.scope)
                for c in children.values()
            ):
                found.append({"position": position, "guardian_id": row.id, "name": row.full_name})
    return {
        "students": [
            {"id": x.student.id, "full_name": x.name, "born_on": x.born_on} for x in same.values()
        ],
        "guardians": found,
        "admission_number": admissions.next_number(ctx, school_id)["number"],
    }


def _links(parents: Sequence[Parent]) -> list[s.GuardianLinkInput]:
    return [
        s.GuardianLinkInput.model_validate(
            {
                "relationship": p.relationship,
                "is_main": p.is_main,
                "guardian_id": p.known_id,
                "guardian": None
                if p.known_id
                else {
                    "full_name": p.name,
                    "phone": p.phone,
                    "email": p.email or None,
                    "address": _cut(p.address, 500),
                    "occupation": _cut(p.occupation, 100),
                },
            }
        )
        for p in parents
    ]


def _keep(ctx: Context, student_id: UUID, child: Child, papers: Sequence[Paper]) -> None:
    """The social category and the files of the application, now part of the record."""
    seen = visibility.see(ctx, student_id)
    if child.social_category:
        row = ctx.db.scalars(
            select(RestrictedDetails).where(RestrictedDetails.student_id == student_id)
        ).one_or_none()
        if row is None:
            ctx.db.add(
                RestrictedDetails(
                    organization_id=ctx.organization.id,
                    student_id=student_id,
                    social_category=child.social_category,
                    version=1,
                )
            )
    for paper in papers:
        extension = "pdf" if paper.media_type == "application/pdf" else "jpg"
        ctx.db.add(
            StudentDocument(
                id=uuid7(),
                organization_id=ctx.organization.id,
                student_id=student_id,
                admission_id=seen.admission.id,
                name=paper.name,
                file_key=storage.save(ctx.organization.id, "document", extension, paper.data),
                media_type=paper.media_type,
                size=len(paper.data),
                added_by=ctx.user.id,
            )
        )
        visibility.record(ctx, seen, "document.added", new={"document": paper.name})
    ctx.db.flush()


def admit(
    ctx: Context,
    school_id: UUID,
    campus_id: UUID,
    child: Child,
    parents: Sequence[Parent],
    papers: Sequence[Paper],
    *,
    joined_on: date,
    admission_number: str | None,
    section_id: UUID | None,
    student_id: UUID | None,
    confirm_duplicate: bool,
) -> tuple[UUID, UUID]:
    """A new student, or a former one who returns. Gives the student and the stay."""
    settings.view_school(ctx, school_id, "student.manage")
    if student_id is None:
        body = s.StudentCreate.model_validate(
            {
                "full_name": child.full_name,
                "born_on": child.born_on,
                "gender": child.gender,
                "joined_on": joined_on,
                "campus_id": campus_id,
                "guardians": _links(parents),
                "admission_number": admission_number,
                "address": _cut(child.address, 500),
                "mother_tongue": _cut(child.mother_tongue, 50),
                "nationality": _cut(child.nationality, 50),
                "previous_school": _cut(child.previous_school, 100),
                "section_id": section_id,
                "confirm_duplicate": confirm_duplicate,
            }
        )
        student_id = people.add(ctx, school_id, body)["id"]
    else:
        # Only a child with this name and date of birth can be "the same child".
        if student_id not in people._same(ctx, child.full_name, child.born_on):
            raise invalid("student_id", "unknown")
        section = None
        if section_id:
            section = academics.change_section(ctx, section_id, "student.enrol")
            if section.campus_id != campus_id:
                raise invalid("section_id", "unknown")
        admissions.readmit(
            ctx,
            student_id,
            s.Readmission(
                campus_id=campus_id, joined_on=joined_on, admission_number=admission_number
            ),
        )
        if section:
            first = max(joined_on, section.year.starts_on)
            seen = visibility.see(ctx, student_id)
            places.place(ctx, section, [seen], first, over_capacity=True)
    assert student_id is not None  # noqa: S101  set by one of the two ways above
    _keep(ctx, student_id, child, papers)
    return student_id, visibility.see(ctx, student_id).admission.id
