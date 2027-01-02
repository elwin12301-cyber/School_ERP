"""Who to tell about an application (feature 010)."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select

from erp.core.request_context import Context
from erp.modules.admissions.models import ApplicantGuardian, Application


@dataclass(frozen=True)
class Applicant:
    school_id: UUID
    campus_id: UUID
    child: str
    name: str  # of the guardian
    phone: str | None
    email: str | None
    status: str


def applicant_news(ctx: Context, application_id: UUID) -> Applicant | None:
    row = ctx.db.get(Application, application_id)
    if row is None or row.scrubbed_at or not row.full_name:
        return None
    query = (
        select(ApplicantGuardian)
        .where(ApplicantGuardian.application_id == row.id)
        .order_by(ApplicantGuardian.is_main.desc())
    )
    guardian = ctx.db.scalars(query).first()
    if guardian is None:
        return None
    return Applicant(
        row.school_id,
        row.campus_id,
        row.full_name,
        guardian.full_name,
        guardian.phone,
        guardian.email,
        row.status,
    )
