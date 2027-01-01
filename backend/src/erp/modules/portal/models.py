"""Tables of data-model.md. Which guardian may see which child, and the privacy notice."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Index, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column

from erp.core.database import Base, Identified, Tenant, Timestamps, tenant_fk


class PortalAccess(Identified, Tenant, Timestamps, Base):
    __tablename__ = "portal_access"
    __table_args__ = (
        UniqueConstraint("organization_id", "guardian_id", "student_id", name="uq_portal_access"),
        Index("ix_portal_access_user", "organization_id", "user_id"),
        Index("ix_portal_access_student", "organization_id", "student_id"),
        # Gone with the student or the guardian. The audit history keeps what happened.
        ForeignKeyConstraint(
            ["organization_id", "student_id"],
            ["students.organization_id", "students.id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organization_id", "guardian_id"],
            ["guardians.organization_id", "guardians.id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organization_id", "user_id", "user_kind"],
            ["users.organization_id", "users.id", "users.kind"],
            name="fk_portal_access_user",
        ),
        tenant_fk("given_by", "users"),
        CheckConstraint("user_kind = 'guardian'", name="user_kind"),
        CheckConstraint("status IN ('active','withdrawn')", name="status"),
        CheckConstraint("(status = 'withdrawn') = (ended_at IS NOT NULL)", name="ended"),
        # One account for each guardian, and one guardian for each account.
        ExcludeConstraint(
            ("organization_id", "="),
            ("guardian_id", "="),
            ("user_id", "<>"),
            name="ex_portal_access_account",
        ),
        ExcludeConstraint(
            ("organization_id", "="),
            ("user_id", "="),
            ("guardian_id", "<>"),
            name="ex_portal_access_guardian",
        ),
    )
    guardian_id: Mapped[UUID]
    student_id: Mapped[UUID]
    user_id: Mapped[UUID]
    user_kind: Mapped[str] = mapped_column(default="guardian", server_default="guardian")
    fees: Mapped[bool]
    status: Mapped[str] = mapped_column(default="active")
    given_by: Mapped[UUID]
    given_at: Mapped[datetime]
    ended_at: Mapped[datetime | None]
    version: Mapped[int] = mapped_column(default=1, server_default="1")


class PortalNotice(Identified, Tenant, Base):
    """Rows are only added. The highest number is shown."""

    __tablename__ = "portal_notices"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "school_id", "number", name="uq_portal_notices_number"),
        tenant_fk("school_id", "schools"),
        tenant_fk("written_by", "users"),
        CheckConstraint("number >= 1", name="number"),
    )
    school_id: Mapped[UUID]
    number: Mapped[int]
    text: Mapped[str]
    written_by: Mapped[UUID]
    at: Mapped[datetime] = mapped_column(server_default=func.now())


class NoticeReading(Tenant, Base):
    """Rows are only added. It means that the notice was shown, not that someone agreed."""

    __tablename__ = "portal_notice_readings"
    __table_args__ = (
        tenant_fk("notice_id", "portal_notices"),
        tenant_fk("user_id", "users"),
    )
    notice_id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(server_default=func.now())


ADD_ONLY = ("portal_notices", "portal_notice_readings")
TABLES = ("portal_access", *ADD_ONLY)
