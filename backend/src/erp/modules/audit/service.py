"""Searching the audit history within the actor's scope (FR-035)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from erp.core import paging
from erp.modules.access import public as access
from erp.modules.audit.models import AuditEvent


def search(
    db: Session,
    scopes: list[access.Scope],
    actor_id: UUID | None,
    target_id: UUID | None,
    action: str | None,
    start: datetime | None,
    end: datetime | None,
    cursor: str | None,
    limit: int,
) -> tuple[list[AuditEvent], str | None]:
    query = select(AuditEvent)
    if access.ORGANIZATION not in scopes:
        schools = [s.school_id for s in scopes if s.type == "school"]
        campuses = [s.campus_id for s in scopes if s.type == "campus"]
        query = query.where(
            or_(AuditEvent.school_id.in_(schools), AuditEvent.campus_id.in_(campuses))
        )
    if actor_id:
        query = query.where(AuditEvent.actor_user_id == actor_id)
    if target_id:
        query = query.where(AuditEvent.target_id == target_id)
    if action:
        query = query.where(AuditEvent.action == action)
    if start:
        query = query.where(AuditEvent.occurred_at >= start)
    if end:
        query = query.where(AuditEvent.occurred_at < end)
    return paging.page(db, query, AuditEvent.id, cursor, limit)
