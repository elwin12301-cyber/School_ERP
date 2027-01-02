"""Deletes the details of applicants who were not admitted, and of closed enquiries (research R9).

The job puts itself in the queue for the next night. The first sign-in of a day starts it.
"""

import calendar
from datetime import datetime, time, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import and_, delete, or_, select, update
from sqlalchemy.orm import Session

from erp.adapters import storage
from erp.core import clock, jobs
from erp.core.tenancy import current_organization
from erp.modules.academics import public as academics
from erp.modules.admissions.models import (
    AdmissionRound,
    AdmissionSettings,
    ApplicantDocument,
    ApplicantGuardian,
    ApplicantSession,
    Application,
    CheckOverride,
    Decision,
    DocumentRequest,
    Enquiry,
    PublicRequest,
    RoundClass,
    StepPlace,
)
from erp.modules.audit import public as audit

KIND = "admission_cleanup"
GONE = ("not_selected", "withdrawn")
PERSONAL = (
    "full_name",
    "search_name",
    "born_on",
    "gender",
    "address",
    "mother_tongue",
    "nationality",
    "previous_school",
    "previous_class",
    "social_category",
    "late_reason",
    "code_hash",
)


def months_before(at: datetime, months: int) -> datetime:
    year, month = divmod(at.year * 12 + at.month - 1 - months, 12)
    day = min(at.day, calendar.monthrange(year, month + 1)[1])
    return at.replace(year=year, month=month + 1, day=day)


@jobs.handler(KIND)
def run(db: Session, _payload: dict[str, Any]) -> None:
    now = clock.now()
    tomorrow = now.date() + timedelta(days=1)
    jobs.enqueue(
        db,
        KIND,
        {},
        key=f"{KIND}:{tomorrow}",
        after=datetime.combine(tomorrow, time(), now.tzinfo) + timedelta(hours=1),
    )
    day_ago = now - timedelta(days=1)
    db.execute(delete(PublicRequest).where(PublicRequest.at < day_ago))
    db.execute(delete(ApplicantSession).where(ApplicantSession.last_used_at < day_ago))
    for settings in db.scalars(select(AdmissionSettings)).all():
        before = months_before(now, settings.keep_months)
        _applications(db, settings.school_id, before)
        _enquiries(db, settings.school_id, before)


def _record(
    db: Session,
    action: str,
    kind: str,
    row: Application | Enquiry,
    campus_id: UUID | None,
    **new: Any,
) -> None:
    event = audit.Event(action, "success", kind, row.id, row.school_id, campus_id, new=new)
    audit.record(db, audit.SYSTEM, event)


def _applications(db: Session, school_id: UUID, before: datetime) -> None:
    """Not admitted: counted from the day it left the choice. An application that never got an
    answer is counted from the end of the year it was for."""
    ended: set[UUID] = academics.years_ended(db, school_id, before.date())
    never_answered = (
        select(RoundClass.id)
        .join(AdmissionRound, AdmissionRound.id == RoundClass.round_id)
        .where(AdmissionRound.year_id.in_(ended))
    )
    query = select(Application).where(
        Application.school_id == school_id,
        Application.scrubbed_at.is_(None),
        or_(
            and_(Application.status.in_(GONE), Application.closed_at < before),
            and_(
                Application.status.not_in((*GONE, "admitted")),
                Application.round_class_id.in_(never_answered),
            ),
        ),
    )
    rows = db.scalars(query.with_for_update()).all()
    for row in rows:
        _scrub(db, row)
        _record(db, "application.scrubbed", "application", row, row.campus_id, number=row.number)


def _scrub(db: Session, row: Application) -> None:
    now = clock.now()
    organization_id = current_organization(db)
    keys = db.scalars(
        delete(ApplicantDocument)
        .where(ApplicantDocument.application_id == row.id)
        .returning(ApplicantDocument.file_key)
    ).all()
    for model in (ApplicantGuardian, StepPlace, ApplicantSession):
        db.execute(delete(model).where(model.application_id == row.id))
    db.execute(
        update(DocumentRequest).where(DocumentRequest.application_id == row.id).values(note=None)
    )
    db.execute(
        update(CheckOverride).where(CheckOverride.application_id == row.id).values(reason="")
    )
    db.execute(
        update(Decision)
        .where(Decision.application_id == row.id)
        .values(reason=None, over_seats_reason=None)
    )
    linked = select(Enquiry).where(Enquiry.application_id == row.id)
    for enquiry in db.scalars(linked):
        _forget(enquiry)
    for name in PERSONAL:
        setattr(row, name, None)
    row.scrubbed_at = now
    db.flush()
    for key in keys:  # deleting again succeeds, should the job have to be repeated
        storage.delete(organization_id, key)


def _forget(row: Enquiry) -> None:
    row.contact_name = row.phone = row.child_name = row.notes = None
    if row.reason is not None:
        row.reason = ""


def _enquiries(db: Session, school_id: UUID, before: datetime) -> None:
    query = select(Enquiry).where(
        Enquiry.school_id == school_id,
        Enquiry.status == "closed",
        Enquiry.closed_at < before,
        Enquiry.contact_name.is_not(None),
    )
    for row in db.scalars(query).all():
        _forget(row)
        _record(db, "enquiry.updated", "enquiry", row, None, status="deleted")
    db.flush()
