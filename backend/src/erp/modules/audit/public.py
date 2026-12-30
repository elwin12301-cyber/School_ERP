"""Audit recording for every module (FR-033 to FR-035)."""

from collections.abc import Mapping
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
    "access.denied": {"permission", "operation", "role", "scope_type", "reason"},
    "isolation.address_mismatch": {"operation"},
    "isolation.origin_mismatch": {"operation"},
    "isolation.organization_supplied": {"operation"},
}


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


def record(db: Session, actor: Actor, event: Event) -> None:
    """Add an event to the current transaction, so it is saved only with the change it describes."""
    if event.action not in FIELDS:
        raise ValueError(f"unknown audit action {event.action}")
    new = _allowed(event.action, event.new)
    if event.person:
        new = {"person": event.person, **(new or {})}
    db.add(
        AuditEvent(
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
    )
    db.flush()


def changes(
    before: Mapping[str, Any], after: Mapping[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    keys = [k for k in after if before.get(k) != after[k]]
    return {k: before.get(k) for k in keys}, {k: after[k] for k in keys}
