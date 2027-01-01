"""Who may see and change admissions of a school.

Whatever is outside a person's view, and everything of a school that has not turned admissions on,
looks as if it did not exist (contracts/permissions.md).
"""

import hashlib
from datetime import timedelta
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from erp.core import clock
from erp.core.errors import conflict, not_found
from erp.core.request_context import Context, register_applicant_reader
from erp.modules.access import public as access
from erp.modules.admissions.models import AdmissionSettings, ApplicantSession


def settings(ctx: Context, school_id: UUID) -> AdmissionSettings:
    """The school's settings. Until the first change they are the usual ones, with version 0."""
    query = select(AdmissionSettings).where(AdmissionSettings.school_id == school_id)
    return ctx.db.scalars(query).one_or_none() or AdmissionSettings(
        school_id=school_id,
        organization_id=ctx.organization.id,
        enabled=False,
        enquiry_form=False,
        offer_days=7,
        keep_months=12,
        number_prefix="ADM",
        next_number=1,
        version=0,
    )


def view_school(ctx: Context, school_id: UUID, code: str = "admission.view") -> None:
    """For the settings themselves, which are reached before admissions is on."""
    known = school_id in ctx.grants.hierarchy.school_names
    if not known or not ctx.grants.holds_in_school(code, school_id):
        raise not_found()


def view(ctx: Context, school_id: UUID, code: str = "admission.view") -> AdmissionSettings:
    view_school(ctx, school_id, code)
    found = settings(ctx, school_id)
    if not found.enabled:
        raise not_found()
    return found


def require_active_school(ctx: Context, school_id: UUID) -> None:
    if school_id not in ctx.grants.hierarchy.active_schools:
        raise conflict("school_suspended")


def change_school(ctx: Context, school_id: UUID, code: str) -> None:
    """Before a change to what the whole school shares."""
    view_school(ctx, school_id)
    access.require(ctx.grants, code, access.school(school_id))
    require_active_school(ctx, school_id)


def sees_campus(ctx: Context, code: str, school_id: UUID, campus_id: UUID) -> bool:
    return ctx.grants.allows(code, access.campus(school_id, campus_id))


def change_campus(ctx: Context, school_id: UUID, campus_id: UUID, code: str) -> None:
    access.require(ctx.grants, code, access.campus(school_id, campus_id))
    require_active_school(ctx, school_id)
    if campus_id not in ctx.grants.hierarchy.active_campuses:
        raise conflict("status_conflict")


def lock(ctx: Context, school_id: UUID) -> None:
    """One change of rounds, seats or numbers at a time in a school, until the transaction ends."""
    ctx.db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"),
        {"k": f"admissions:{school_id}"},
    )
    ctx.db.expire_all()  # read again whatever was read before waiting


IDLE = timedelta(minutes=30)


def digest(secret: str) -> bytes:
    """What is kept of a secret that was made at random."""
    return hashlib.sha256(secret.encode()).digest()


def _applicant(db: Session, token: str) -> UUID | None:
    """The application that a family's token opens, until it was left unused for too long."""
    query = select(ApplicantSession).where(ApplicantSession.token_hash == digest(token))
    found = db.scalars(query).one_or_none()
    if found is None or clock.now() - found.last_used_at > IDLE:
        return None
    found.last_used_at = clock.now()
    return found.application_id


register_applicant_reader(_applicant)
