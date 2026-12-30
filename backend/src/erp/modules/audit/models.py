from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column

from erp.core.database import Base, Identified, Tenant


class AuditEvent(Identified, Tenant, Base):
    __tablename__ = "audit_events"
    __table_args__ = (
        CheckConstraint(
            "actor_type IN ('user','platform','system','anonymous')", name="actor_type"
        ),
        CheckConstraint("result IN ('success','denied','failed')", name="result"),
        Index("ix_audit_events_time", "organization_id", "occurred_at", "id"),
        Index("ix_audit_events_actor", "organization_id", "actor_user_id", "occurred_at"),
        Index("ix_audit_events_action", "organization_id", "action", "occurred_at"),
        Index("ix_audit_events_target", "organization_id", "target_id", "occurred_at"),
    )
    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    occurred_at: Mapped[datetime]
    actor_type: Mapped[str]
    # No foreign keys for people and items: events must outlive them.
    actor_user_id: Mapped[UUID | None]
    actor_label: Mapped[str]
    action: Mapped[str]
    target_type: Mapped[str | None]
    target_id: Mapped[UUID | None]
    school_id: Mapped[UUID | None]
    campus_id: Mapped[UUID | None]
    result: Mapped[str]
    old_values: Mapped[dict[str, Any] | None]
    new_values: Mapped[dict[str, Any] | None]
    ip_address: Mapped[str | None]
    request_id: Mapped[str | None]
