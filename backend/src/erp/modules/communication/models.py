"""Tables of specs/010-communication/data-model.md."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, Index, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from erp.core.database import Base, Identified, Tenant, Timestamps, tenant_fk

PHONE_WAYS = ("sms", "whatsapp")
WAYS = ("email", *PHONE_WAYS)
EVENTS = (
    "absence",
    "result",
    "fee_due",
    "fee_overdue",
    "leave",
    "admission",
    "missed_bus",
    "book_due",
    "book_overdue",
    "book_ready",
)


class Versioned:
    version: Mapped[int] = mapped_column(default=1, server_default="1")


class Settings(Tenant, Versioned, Timestamps, Base):
    __tablename__ = "comm_settings"
    __table_args__ = (tenant_fk("school_id", "schools"),)
    school_id: Mapped[UUID] = mapped_column(primary_key=True)
    enabled: Mapped[bool] = mapped_column(default=False, server_default="false")
    email_on: Mapped[bool] = mapped_column(default=True, server_default="true")
    quiet_from: Mapped[str | None]  # HH:MM in the organization's time zone
    quiet_to: Mapped[str | None]


class Account(Tenant, Versioned, Timestamps, Base):
    __tablename__ = "comm_accounts"
    __table_args__ = (
        tenant_fk("school_id", "schools"),
        CheckConstraint("way IN ('sms','whatsapp')", name="way"),
        CheckConstraint("monthly_limit >= 0", name="limit"),
    )
    school_id: Mapped[UUID] = mapped_column(primary_key=True)
    way: Mapped[str] = mapped_column(primary_key=True)
    provider: Mapped[str]
    key_id: Mapped[str]
    secret: Mapped[bytes]
    monthly_limit: Mapped[int]
    tested_at: Mapped[datetime | None]
    on: Mapped[bool] = mapped_column(default=False, server_default="false")


class Rule(Tenant, Versioned, Timestamps, Base):
    __tablename__ = "comm_rules"
    __table_args__ = (tenant_fk("school_id", "schools"),)
    school_id: Mapped[UUID] = mapped_column(primary_key=True)
    event: Mapped[str] = mapped_column(primary_key=True)
    on: Mapped[bool]
    send_at: Mapped[str | None]
    text: Mapped[str | None]


class Circular(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "circulars"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "event_key", name="uq_circulars_event"),
        tenant_fk("school_id", "schools"),
        CheckConstraint("kind IN ('circular','alert','automatic')", name="kind"),
        CheckConstraint(
            "status IN ('draft','waiting','sending','sent','withdrawn')", name="status"
        ),
        CheckConstraint("approved_by <> written_by", name="second_person"),
        Index("ix_circulars_school", "organization_id", "school_id", "id"),
    )
    school_id: Mapped[UUID]
    campus_id: Mapped[UUID | None]  # none when more than one campus can be reached
    kind: Mapped[str]
    event: Mapped[str | None]  # of an automatic notice
    event_key: Mapped[str | None]
    audience: Mapped[dict[str, Any]]
    answer_wanted: Mapped[bool] = mapped_column(default=False, server_default="false")
    file_key: Mapped[str | None]
    media_type: Mapped[str | None]
    send_at: Mapped[datetime | None]
    status: Mapped[str] = mapped_column(default="draft", server_default="draft")
    written_by: Mapped[UUID | None]
    approved_by: Mapped[UUID | None]
    sent_at: Mapped[datetime | None]
    withdrawn_by: Mapped[UUID | None]
    reason: Mapped[str | None]


class CircularText(Tenant, Base):
    __tablename__ = "circular_texts"
    __table_args__ = (tenant_fk("circular_id", "circulars"),)
    circular_id: Mapped[UUID] = mapped_column(primary_key=True)
    language: Mapped[str] = mapped_column(primary_key=True)
    title: Mapped[str]
    body: Mapped[str]


class Recipient(Identified, Tenant, Base):
    """One person a circular is for: a guardian, a staff account or an applicant."""

    __tablename__ = "comm_recipients"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("circular_id", "guardian_id", name="uq_comm_recipients_guardian"),
        UniqueConstraint("circular_id", "user_id", name="uq_comm_recipients_user"),
        UniqueConstraint("circular_id", "application_id", name="uq_comm_recipients_applicant"),
        tenant_fk("circular_id", "circulars"),
        CheckConstraint(
            "num_nonnulls(guardian_id, user_id, application_id) = 1", name="one_person"
        ),
        Index("ix_comm_recipients_guardian", "organization_id", "guardian_id"),
        Index("ix_comm_recipients_user", "organization_id", "user_id"),
    )
    circular_id: Mapped[UUID]
    guardian_id: Mapped[UUID | None]
    user_id: Mapped[UUID | None]
    application_id: Mapped[UUID | None]
    student_ids: Mapped[list[str]] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    portal: Mapped[bool] = mapped_column(default=False, server_default="false")
    seen_at: Mapped[datetime | None]
    answer: Mapped[bool | None]
    answered_at: Mapped[datetime | None]


class Delivery(Identified, Tenant, Base):
    __tablename__ = "comm_deliveries"
    __table_args__ = (
        UniqueConstraint("recipient_id", "way", name="uq_comm_deliveries"),
        tenant_fk("recipient_id", "comm_recipients"),
        CheckConstraint("way IN ('email','sms','whatsapp')", name="way"),
        CheckConstraint(
            "status IN ('waiting','sending','sent','delivered','failed','unknown','not_possible')",
            name="status",
        ),
    )
    recipient_id: Mapped[UUID]
    way: Mapped[str]
    status: Mapped[str] = mapped_column(default="waiting", server_default="waiting")
    reason: Mapped[str | None]
    tries: Mapped[int] = mapped_column(default=0, server_default="0")
    at: Mapped[datetime] = mapped_column(server_default=func.now())


class Preference(Identified, Tenant, Base):
    __tablename__ = "comm_preferences"
    __table_args__ = (
        UniqueConstraint("organization_id", "guardian_id", "way", name="uq_comm_pref_guardian"),
        UniqueConstraint("organization_id", "user_id", "way", name="uq_comm_pref_user"),
        CheckConstraint("num_nonnulls(guardian_id, user_id) = 1", name="one_person"),
        CheckConstraint("way IN ('email','sms','whatsapp')", name="way"),
    )
    guardian_id: Mapped[UUID | None]
    user_id: Mapped[UUID | None]
    way: Mapped[str]
    allowed: Mapped[bool]
    agreed_at: Mapped[datetime]
    set_by: Mapped[UUID]


class Thread(Identified, Tenant, Base):
    __tablename__ = "comm_threads"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("student_id", "guardian_id", "teacher_id", name="uq_comm_threads"),
        tenant_fk("school_id", "schools"),
        tenant_fk("student_id", "students"),
        tenant_fk("guardian_id", "guardians"),
        tenant_fk("guardian_user_id", "users"),
        tenant_fk("teacher_id", "users"),
    )
    school_id: Mapped[UUID]
    campus_id: Mapped[UUID]
    student_id: Mapped[UUID]
    guardian_id: Mapped[UUID]
    guardian_user_id: Mapped[UUID]
    teacher_id: Mapped[UUID]
    last_at: Mapped[datetime] = mapped_column(server_default=func.now())
    mailed_at: Mapped[datetime | None]  # the last email about this conversation


class ThreadMessage(Identified, Tenant, Base):
    __tablename__ = "comm_thread_messages"
    __table_args__ = (
        tenant_fk("thread_id", "comm_threads"),
        tenant_fk("by", "users"),
        Index("ix_comm_thread_messages", "organization_id", "thread_id", "id"),
    )
    thread_id: Mapped[UUID]
    by: Mapped[UUID]
    body: Mapped[str]
    at: Mapped[datetime] = mapped_column(server_default=func.now())
    seen_at: Mapped[datetime | None]


class ThreadOpening(Identified, Tenant, Base):
    __tablename__ = "comm_thread_openings"
    __table_args__ = (tenant_fk("thread_id", "comm_threads"), tenant_fk("by", "users"))
    thread_id: Mapped[UUID]
    by: Mapped[UUID]
    reason: Mapped[str]
    at: Mapped[datetime] = mapped_column(server_default=func.now())


TABLES = tuple(
    model.__tablename__
    for model in (
        Settings, Account, Rule, Circular, CircularText, Recipient, Delivery, Preference, Thread,
        ThreadMessage, ThreadOpening,
    )
)  # fmt: skip
