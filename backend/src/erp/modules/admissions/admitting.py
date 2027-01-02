"""Turning an accepted application into a student without typing it again (Story 5)."""

from typing import Any
from uuid import UUID

from sqlalchemy import select

from erp.adapters import storage
from erp.core import clock
from erp.core.errors import conflict
from erp.core.request_context import Context
from erp.modules.admissions import applications, files
from erp.modules.admissions import schemas as s
from erp.modules.admissions.models import ApplicantGuardian, Application
from erp.modules.fees import public as fees
from erp.modules.students import public as students

# The names that the files carry in the student's record.
NAMES = {
    "birth_certificate": "Birth certificate",
    "previous_report": "Last report card",
    "transfer_certificate": "Transfer certificate",
    "photograph": "Photograph of the child",
    "address_proof": "Proof of address",
    "category_certificate": "Category certificate",
    "other": "Another document",
}


def _accepted(ctx: Context, application_id: UUID) -> Application:
    row = applications.change(ctx, application_id, "admission.admit")
    if row.status != "accepted":
        raise conflict("status_conflict")
    return row


def _guardians(ctx: Context, application_id: UUID) -> list[ApplicantGuardian]:
    query = select(ApplicantGuardian).where(ApplicantGuardian.application_id == application_id)
    return list(ctx.db.scalars(query.order_by(ApplicantGuardian.position)))


def proposal(ctx: Context, application_id: UUID) -> dict[str, Any]:
    row = _accepted(ctx, application_id)
    assert row.full_name and row.born_on  # noqa: S101  only scrubbed ones have none
    phones = [g.phone or "" for g in _guardians(ctx, row.id)]
    return students.proposal(ctx, row.school_id, row.full_name, row.born_on, phones)


def admit(ctx: Context, application_id: UUID, body: s.Admit) -> dict[str, UUID]:
    """All or nothing: one transaction makes the student and closes the application."""
    row = _accepted(ctx, application_id)
    if row.version != body.version:
        raise conflict("changed")
    assert row.full_name and row.born_on and row.gender  # noqa: S101  only scrubbed ones have none
    child = students.NewChild(
        full_name=row.full_name,
        born_on=row.born_on,
        gender=row.gender,
        address=row.address,
        mother_tongue=row.mother_tongue,
        nationality=row.nationality,
        previous_school=row.previous_school,
        social_category=row.social_category,
    )
    parents = [
        students.Parent(
            name=g.full_name or "",
            relationship=g.relationship,
            phone=g.phone or "",
            email=g.email,
            address=g.address,
            occupation=g.occupation,
            is_main=g.is_main,
            known_id=body.guardian_matches.get(g.position),
        )
        for g in _guardians(ctx, row.id)
    ]
    papers = [
        students.Paper(NAMES[d.kind], storage.read(ctx.organization.id, d.file_key), d.media_type)
        for d in files.of(ctx, row.id)
    ]
    row.student_id, row.admission_id = students.admit(
        ctx,
        row.school_id,
        row.campus_id,
        child,
        parents,
        papers,
        joined_on=body.joined_on,
        admission_number=body.admission_number,
        section_id=body.section_id,
        student_id=body.student_id,
        confirm_duplicate=body.confirm_duplicate,
    )
    # Together with the student, as the database asks, before anything else is read or written.
    row.status, row.closed_at = "admitted", clock.now()
    row.version += 1
    ctx.db.flush()
    fees.applicants.carry_over(ctx, row.id, row.student_id, row.campus_id)
    applications.record(ctx, "application.admitted", row, status="admitted")
    return {"student_id": row.student_id}
