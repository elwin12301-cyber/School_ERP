"""Audit recording for every module (FR-033 to FR-035)."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal
from uuid import UUID

from sqlalchemy.orm import Session

from erp.core import clock
from erp.core.tenancy import current_organization
from erp.modules.audit.models import AuditEvent

Result = Literal["success", "denied", "failed"]
ActorType = Literal["user", "platform", "system", "anonymous"]

_USER = {"full_name", "username", "email", "status", "language", "reason"}
_PLACE = {"name", "location", "status", "reason"}
_ASSIGN = {"role", "role_id", "scope_type", "school_id", "campus_id", "user_id"}
_YEAR = {"name", "starts_on", "ends_on", "status", "terms", "reason"}
_COPIED = ("classes", "class_subjects", "combinations", "sections", "teachers")
_CLASS = {"name", "board", "position", "status"}
_SUBJECT = {"name", "reference", "status"}
_COMBINATION = {"year", "class", "name", "subjects", "status"}
_SECTION = {"year", "class", "name", "capacity", "medium", "room", "status"}
_TEACHING = {"year", "class", "section", "subject", "starts_on", "ends_on"}

_PERSONAL = {
    "born_on",
    "gender",
    "mother_tongue",
    "nationality",
    "previous_school",
}
_STUDENT = {"name", "address", "reason", "photograph", *_PERSONAL}
_GUARDIAN = {
    "guardian",
    "relationship",
    "is_main",
    "is_emergency",
    "phone",
    "other_phone",
    "email",
    "address",
    "occupation",
    "language",
}
_STAY = {"school", "number", "joined_on", "last_day", "reason", "note", "house", "campus"}
_PLACED = {"year", "class", "section", "starts_on", "ends_on", "roll_number", "decision"}
_REGISTER = {"year", "class", "section", "on", "counts", "changes", "reason"}
_LEAVE = {"first_day", "last_day", "kind", "asked_by", "note", "status", "reason", "days_changed"}
_CALENDAR = {
    "year",
    "kind",
    "name",
    "starts_on",
    "ends_on",
    "campus",
    "classes",
    "registers",
}
_FEE = {
    "amount",
    "balance",
    "charges",
    "receipt",
    "method",
    "kind",
    "reason",
    "note",
    "year",
    "late_left_out",
    "late_reason",
    "summary",
}
_RESULT = {
    "year",
    "class",
    "section",
    "exam",
    "period",
    "subject",
    "students",
    "reason",
    "note",
    "what",
    "value",
    "cards",
    "rows",
    "release_at",
}
_PORTAL = {"guardian", "fees", "status"}
_PAYMENT = {"amount", "balance", "receipt", "kind", "way", "note", "provider_number"}
_ADMISSION = {
    "number",
    "round",
    "class",
    "status",
    "reason",
    "note",
    "seats",
    "position",
    "last_day",
    "kind",
    "changed",
}
_ROUND = {"name", "year", "opens_on", "closes_on", "status", "class", "seats", "fees", "steps_on"}
_RESTRICTED = {"contact_note", "pen", "apaar_id", "social_category"}

# Every action, with the only fields that may be stored for it. Anything else is dropped, so a
# password, code or token cannot reach the audit history by accident.
FIELDS: dict[str, set[str]] = {
    "session.sign_in": {"method", "reason"},
    "session.sign_out": set(),
    "session.ended": {"session_id"},
    "session.ended_all": set(),
    "session.blocked": {"reason"},
    "password.changed": set(),
    "password.reset_requested": set(),
    "password.reset": set(),
    "password.admin_reset": {"method"},
    "mfa.enabled": set(),
    "mfa.disabled": set(),
    "mfa.failed": set(),
    "mfa.recovery_code_used": set(),
    "mfa.recovery_codes_replaced": set(),
    "mfa.admin_reset": {"reason"},
    "google.linked": {"email"},
    "google.unlinked": {"email"},
    "invitation.requested": set(),
    "invitation.revoked": set(),
    "invitation.accepted": {"method"},
    "email.verified": {"email"},
    "user.created": _USER,
    "user.updated": _USER,
    "user.deactivated": _USER,
    "user.reactivated": _USER,
    "role.created": {"name", "description", "permissions", "status"},
    "role.updated": {"name", "description", "permissions", "status"},
    "assignment.created": _ASSIGN,
    "assignment.removed": _ASSIGN,
    "organization.created": {"name", "slug", "reason"},
    "organization.updated": {
        "name",
        "default_language",
        "time_zone",
        "google_enabled",
        "google_domains",
        "idle_minutes",
        "max_session_minutes",
    },
    "organization.logo_updated": set(),
    "organization.suspended": {"status", "reason"},
    "organization.reactivated": {"status", "reason"},
    "school.created": _PLACE,
    "school.updated": _PLACE,
    "school.suspended": _PLACE,
    "school.reactivated": _PLACE,
    "campus.created": _PLACE,
    "campus.updated": _PLACE,
    "academic_year.created": _YEAR,
    "academic_year.updated": _YEAR,
    "academic_year.deleted": _YEAR,
    "academic_year.made_current": _YEAR,
    "academic_year.closed": _YEAR,
    "academic_year.reopened": _YEAR,
    "academic_year.copied": _YEAR | {"from", *_COPIED},
    "board.created": {"name"},
    "board.updated": {"name"},
    "board.deleted": {"name"},
    "class.created": _CLASS,
    "class.updated": _CLASS,
    "class.deleted": _CLASS,
    "class.reordered": {"classes"},
    "subject.created": _SUBJECT,
    "subject.updated": _SUBJECT,
    "subject.deleted": _SUBJECT,
    "class_subjects.updated": {"year", "class", "added", "removed", "changed"},
    "combination.created": _COMBINATION,
    "combination.updated": _COMBINATION,
    "combination.deleted": _COMBINATION,
    "section.created": _SECTION,
    "section.updated": _SECTION,
    "section.deleted": _SECTION,
    "teaching.assigned": _TEACHING,
    "teaching.ended": _TEACHING,
    "teaching.removed": _TEACHING,
    "student.created": _STUDENT | {"number", "joined_on"},
    "student.updated": _STUDENT,
    "student.deleted": _STUDENT | {"number"},
    "student.restricted_viewed": {"details"},
    "student.restricted_updated": _RESTRICTED,
    "guardian.added": _GUARDIAN,
    "guardian.updated": _GUARDIAN,
    "guardian.removed": _GUARDIAN,
    "admission.created": _STAY,
    "admission.updated": _STAY,
    "admission.ended": _STAY,
    "admission.leaving_cancelled": _STAY,
    "admission.certificate": {"number", "issued_on", "copy", "reason"},
    "enrolment.created": _PLACED,
    "enrolment.updated": _PLACED,
    "enrolment.moved": _PLACED,
    "enrolment.removed": _PLACED,
    "enrolment.numbered": {"year", "class", "section", "students", "order"},
    "choices.updated": {"year", "class", "combination", "subjects"},
    "promotion.saved": {"year", "section", "promoted", "repeated", "not_continuing"},
    "document.added": {"document"},
    "document.viewed": {"document"},
    "document.deleted": {"document"},
    "consent.recorded": {"purpose", "state", "on", "method", "guardian"},
    "consent_purpose.created": {"name", "description", "status"},
    "consent_purpose.updated": {"name", "description", "status"},
    "student_settings.updated": {
        "number_prefix",
        "number_digits",
        "next_number",
        "pen",
        "apaar_id",
        "social_category",
    },
    "house.created": {"name", "status"},
    "house.updated": {"name", "status"},
    "house.deleted": {"name", "status"},
    "house.shared_out": {"year", "class", "section", "students"},
    "student_import.started": {"year", "file"},
    "student_import.saved": {"year", "students", "guardians", "places"},
    "student_import.cancelled": {"year"},
    "student_export.downloaded": {"columns", "students", "year", "class", "section", "status"},
    "attendance.marked": _REGISTER,
    "attendance.changed": _REGISTER,
    "attendance.downloaded": {"year", "class", "section", "month", "students"},
    "attendance_settings.updated": {"edit_days", "low_percentage"},
    "absence.contacted": {"on", "result", "kind", "note"},
    "leave.recorded": _LEAVE,
    "leave.updated": _LEAVE,
    "leave.cancelled": _LEAVE,
    "school_days.updated": {"year", "weekly_off", "registers"},
    "calendar_day.created": _CALENDAR,
    "calendar_day.updated": _CALENDAR,
    "calendar_day.deleted": _CALENDAR,
    "fee_settings.updated": {"receipt_prefix", "cheque_return_charge", "late_rule"},
    "fee_head.created": {"name", "applies_to", "status"},
    "fee_head.updated": {"name", "status"},
    "fee_plan.updated": {"year", "class", "instalments", "total"},
    "fee_plan.copied": {"year", "from", "increase_percent", "classes"},
    "concession_kind.created": {"name", "status"},
    "concession_kind.updated": {"name", "status"},
    "fee.charged": _FEE,
    "fee.optional_changed": {"year", "fee_heads"},
    "fee.collected": _FEE,
    "fee.advance_used": _FEE,
    "fee.cheque_cleared": _FEE,
    "fee.cheque_returned": _FEE,
    "fee.requested": _FEE,
    "fee.approved": _FEE,
    "fee.refused": _FEE,
    "fee.withdrawn": _FEE,
    "fee.receipt_printed": {"receipt", "copies"},
    "fee.follow_up": {"result", "note", "promised_on"},
    "fee_day.closed": {"on", "expected_cash", "counted_cash", "note"},
    "fee_list.downloaded": {"from", "to", "rows", "kind", "class"},
    "exam_settings.updated": {"card", "ranks", "areas_required", "remarks_required"},
    "grading_scale.created": {"name", "kind", "grades", "status"},
    "grading_scale.updated": {"name", "grades", "status"},
    "co_scholastic_area.created": {"name", "status"},
    "co_scholastic_area.updated": {"name", "status"},
    "exam.created": {"year", "name", "starts_on", "ends_on"},
    "exam.updated": {"year", "name", "starts_on", "ends_on", "term", "position"},
    "exam.deleted": {"year", "name"},
    "assessment_plan.updated": {"year", "class", "scale", "exams", "pass_percent", "sheets"},
    "assessment_plan.copied": {"year", "class", "from"},
    "exam_timetable.updated": {"exam", "class", "papers"},
    "marks.started": _RESULT,
    "marks.submitted": _RESULT,
    "marks.returned": _RESULT,
    "marks.student_added": _RESULT,
    "assessment.saved": _RESULT,
    "result.published": _RESULT,
    "result.downloaded": _RESULT,
    "result.correction_asked": _RESULT,
    "result.correction_approved": _RESULT,
    "result.correction_refused": _RESULT,
    "result.correction_withdrawn": _RESULT,
    "portal_access.given": _PORTAL,
    "portal_access.changed": _PORTAL,
    "portal_access.ended": _PORTAL,
    "portal_letter.created": {"guardian", "students"},
    "portal_letter.used": {"replaced"},
    "portal_letter.failed": {"reason"},
    "portal_notice.written": {"number"},
    "portal_notice.shown": {"number"},
    "report_card.downloaded": {"period"},
    "receipt.downloaded": {"receipt"},
    "leave_request.created": _LEAVE | {"answer"},
    "leave_request.accepted": _LEAVE | {"answer"},
    "leave_request.refused": _LEAVE | {"answer"},
    "leave_request.withdrawn": _LEAVE | {"answer"},
    "result.release_changed": _RESULT,
    "payment_account.connected": {"provider", "key_ending", "test", "reason"},
    "payment_account.refused": {"provider", "reason"},
    "payment_settings.updated": {"online", "part_payments", "lowest_amount"},
    "payment.started": _PAYMENT,
    "payment.confirmed": _PAYMENT,
    "payment.failed": _PAYMENT,
    "payment.refund_sent": _PAYMENT,
    "payment.refunded": _PAYMENT,
    "payment.refund_refused": _PAYMENT,
    "payment.chargeback": _PAYMENT,
    "payment.chargeback_won": _PAYMENT,
    "payment_problem.found": _PAYMENT,
    "payment_problem.closed": _PAYMENT,
    "payment_message.refused": {"reason"},
    "admission_settings.updated": {
        "enabled",
        "enquiry_form",
        "offer_days",
        "keep_months",
        "number_prefix",
        "next_number",
    },
    "admission_notice.written": {"number"},
    "admission_round.created": _ROUND,
    "admission_round.updated": _ROUND,
    "admission_round.deleted": _ROUND,
    "admission_class.added": _ROUND,
    "admission_class.updated": _ROUND,
    "admission_class.removed": _ROUND,
    "application.received": _ADMISSION,
    "application.entered": _ADMISSION,
    "application.updated": _ADMISSION,
    "application.checked": _ADMISSION,
    "application.check_overridden": _ADMISSION,
    "application.code_replaced": _ADMISSION,
    "application.withdrawn": _ADMISSION,
    "application.decided": _ADMISSION,
    "application.answered": _ADMISSION,
    "application.admitted": _ADMISSION,
    "application.scrubbed": _ADMISSION,
    "application_document.added": _ADMISSION,
    "application_document.viewed": _ADMISSION,
    "application_document.deleted": _ADMISSION,
    "application_document.checked": _ADMISSION,
    "application_document.requested": _ADMISSION,
    "admission_draw.held": {"class", "students", "reason"},
    "selection_step.saved": {"kind", "on", "starts_at", "place", "bring", "places"},
    "selection_step.given": {"applications"},
    "selection_result.recorded": {"marks", "remark", "absent", "reason"},
    "admission_step.created": {"class", "kind", "on", "places"},
    "admission_step.updated": {"class", "kind", "on", "places"},
    "admission_step.deleted": {"class", "kind", "on", "places"},
    "admission_step.placed": {"number", "kind", "on"},
    "admission_step.result": {"number", "kind", "on"},
    "enquiry.created": {"class", "status", "kind"},
    "enquiry.updated": {"class", "status", "kind", "reason"},
    "applicant_fee.collected": {"number", "amount", "method", "receipt", "kind"},
    "applicant_fee.refund_asked": {"number", "amount", "method", "reason", "receipt"},
    "applicant_fee.refunded": {"number", "amount", "method", "reason", "receipt"},
    "applicant_fee.refund_refused": {"number", "amount", "reason"},
    "admission_list.downloaded": {"rows", "round", "class", "status"},
    "hr_settings.updated": {
        "enabled",
        "leave_year_month",
        "number_prefix",
        "next_number",
        "teaching_offs",
        "other_offs",
        "day_basis",
    },
    "hr_staff.added": {"number", "name", "designation", "joined_on"},
    "hr_staff.updated": {"number", "name", "fields"},
    "hr_correction.asked": {"number"},
    "hr_correction.answered": {"number", "accepted"},
    "hr_document.added": {"number", "kind"},
    "hr_document.viewed": {"number", "kind"},
    "hr_leave_type.saved": {"name", "days_per_year", "carry_over", "paid", "active"},
    "hr_leave.asked": {"number", "first_day", "last_day", "status"},
    "hr_leave.decided": {"number", "first_day", "last_day", "status"},
    "hr_balance.adjusted": {"number", "days", "reason"},
    "hr_day.recorded": {"on", "people", "reason", "changes"},
    "hr_month.closed": {"month"},
    "hr_day_change.asked": {"number", "on", "status", "reason"},
    "hr_day_change.decided": {"number", "on", "status", "approved"},
    "hr_salary_part.saved": {"name", "kind", "wage", "active"},
    "hr_rates.confirmed": {"kind", "from_day"},
    "hr_salary.set": {"number", "from_day"},
    "hr_identity.viewed": {"number"},
    "hr_identity.changed": {"number", "fields"},
    "hr_advance.saved": {"number", "reason"},
    "hr_payroll.prepared": {"month", "people"},
    "hr_payroll.input_changed": {"month", "number", "fields"},
    "hr_payroll.approved": {"month", "people"},
    "hr_payroll.paid": {"month", "paid_on", "method"},
    "hr_payroll.downloaded": {"month", "rows"},
    "hr_slip.downloaded": {"month", "number"},
    "hr_leaving.set": {"number", "left_on", "reason"},
    "hr_leaving.ended": {"number"},
    "hr_letter.made": {"number", "kind"},
    "hr_letter.downloaded": {"number", "kind"},
    "hr_list.downloaded": {"rows"},
    "comm_settings.updated": {"enabled", "email_on", "quiet_from", "quiet_to"},
    "comm_way.saved": {"way", "provider", "monthly_limit", "on"},
    "comm_way.tested": {"way", "result"},
    "comm_rule.saved": {"event", "on", "send_at"},
    "comm_circular.written": {"kind", "to", "status"},
    "comm_circular.changed": {"kind", "to", "status"},
    "comm_circular.sent": {"kind", "to", "status", "people"},
    "comm_circular.approved": {"kind", "to"},
    "comm_circular.withdrawn": {"kind", "reason"},
    "comm_preference.set": {"way", "allowed"},
    "comm_thread.opened": {"reason"},
    "transport_settings.updated": {"enabled", "one_way_percent", "warning_days", "provider"},
    "transport_vehicle.saved": {"registration", "seats", "off_road"},
    "transport_crew.saved": {"name", "kind", "status"},
    "transport_licence.viewed": {"name"},
    "transport_paper.saved": {"kind", "ends_on"},
    "transport_route.saved": {"name", "status", "reason"},
    "transport_stops.saved": {"name", "stops"},
    "transport_amounts.saved": {"year", "stops"},
    "transport_allocation.saved": {"route", "starts_on", "ends_on"},
    "transport_charges.made": {"charged", "reversals_asked"},
    "transport_trip.changed": {"route", "on", "direction", "reason"},
    "transport_trip.closed": {"route", "on", "direction"},
    "transport_event.recorded": {"kind"},
    "transport_maintenance.recorded": {"kind", "cost"},
    "transport_device.saved": {"registration"},
    "library_settings.updated": {"enabled", "students", "staff"},
    "library_title.saved": {"name"},
    "library_copies.added": {"name", "copies"},
    "library_copy.changed": {"number", "state", "reason"},
    "library_books.imported": {"titles", "copies"},
    "library_loan.lent": {"number", "reason"},
    "library_loan.returned": {"number"},
    "library_loan.renewed": {"number"},
    "library_loan.corrected": {"number", "reason"},
    "library_fine.made": {"kind", "amount"},
    "library_fine.changed": {"change", "amount", "reason"},
    "library_reservation.made": set(),
    "library_reservation.cancelled": set(),
    "library_stock.started": set(),
    "library_stock.closed": {"missing"},
    "library_stock.decided": {"approved"},
    "library_digital.saved": {"name"},
    "library_digital.removed": {"name"},
    "access.denied": {"permission", "operation", "role", "scope_type", "reason"},
    "isolation.address_mismatch": {"operation"},
    "isolation.origin_mismatch": {"operation"},
    "isolation.organization_supplied": {"operation"},
}


# Who may read the values of an event about a student (feature 003, FR-019). Everyone else who may
# read the history sees that something changed, but not the values or whose record it was.
_READ = {
    "student.restricted_viewed": "student.view_restricted",
    "student.restricted_updated": "student.view_restricted",
    "document": "student.view_restricted",
    "guardian": "student.view_contacts",
    "consent": "student.view_personal",
    "student": "student.view_personal",
    "admission": "student.view_personal",
    "enrolment": "student.view_all",
    "choices": "student.view_personal",
    "attendance": "attendance.view_all",
    "absence": "attendance.view_all",
    "leave": "attendance.view_all",
    "fee": "fee.view",
    "fee_day": "fee.view",
    "fee_plan": "fee.view",
    "fee_settings": "fee.view",
    "fee_list": "fee.view",
    "marks": "result.view_all",
    "portal_access": "student.view_contacts",
    "portal_letter": "student.view_contacts",
    "report_card": "result.view_all",
    "receipt": "fee.view",
    "leave_request": "attendance.view_all",
    "payment": "fee.view",
    "payment_problem": "fee.view",
    "assessment": "result.view_all",
    "result": "result.view_all",
}
_READ_FIELDS = {"person": "student.view_all", "address": "student.view_contacts"}


def permission_to_read(action: str, field: str) -> str | None:
    """The permission needed to see one value of an event. None if the history is enough."""
    needed = _READ.get(action) or _READ.get(action.split(".")[0])
    return _READ_FIELDS.get(field, needed) if needed else None


@dataclass(frozen=True)
class Actor:
    type: ActorType
    label: str
    user_id: UUID | None = None
    ip_address: str | None = None
    request_id: str | None = None


SYSTEM = Actor("system", "System")


@dataclass(frozen=True)
class Event:
    action: str
    result: Result = "success"
    target_type: str | None = None
    target_id: UUID | None = None
    school_id: UUID | None = None
    campus_id: UUID | None = None
    old: Mapping[str, Any] | None = None
    new: Mapping[str, Any] | None = field(default=None)
    person: str | None = None  # whose account it was, for readers of the history


def _plain(value: Any) -> Any:
    if isinstance(value, UUID | date):
        return str(value)
    if isinstance(value, list | tuple | set | frozenset):
        items = [_plain(v) for v in value]
        return sorted(items) if isinstance(value, set | frozenset) else items
    return value


def _allowed(action: str, values: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if values is None:
        return None
    return {k: _plain(v) for k, v in values.items() if k in FIELDS[action]}


def _row(db: Session, actor: Actor, event: Event) -> AuditEvent:
    if event.action not in FIELDS:
        raise ValueError(f"unknown audit action {event.action}")
    new = _allowed(event.action, event.new)
    if event.person:
        new = {"person": event.person, **(new or {})}
    return AuditEvent(
        organization_id=current_organization(db),
        occurred_at=clock.now(),
        actor_type=actor.type,
        actor_user_id=actor.user_id,
        actor_label=actor.label,
        action=event.action,
        target_type=event.target_type,
        target_id=event.target_id,
        school_id=event.school_id,
        campus_id=event.campus_id,
        result=event.result,
        old_values=_allowed(event.action, event.old),
        new_values=new,
        ip_address=actor.ip_address,
        request_id=actor.request_id,
    )


def record(db: Session, actor: Actor, event: Event) -> None:
    """Add an event to the current transaction, so it is saved only with the change it describes."""
    record_all(db, actor, [event])


def record_all(db: Session, actor: Actor, events: Iterable[Event]) -> None:
    db.add_all(_row(db, actor, event) for event in events)
    db.flush()


def changes(
    before: Mapping[str, Any], after: Mapping[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    keys = [k for k in after if before.get(k) != after[k]]
    return {k: before.get(k) for k in keys}, {k: after[k] for k in keys}
