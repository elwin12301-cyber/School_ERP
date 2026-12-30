from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Text

from erp.core.database import Base, Identified, Tenant, Timestamps, tenant_fk


class Organization(Identified, Timestamps, Base):
    __tablename__ = "organizations"
    __table_args__ = (
        Index(
            "uq_organizations_one_platform",
            "kind",
            unique=True,
            postgresql_where=text("kind = 'platform'"),
        ),
        CheckConstraint("kind IN ('customer','platform')", name="kind"),
        CheckConstraint("status IN ('active','suspended')", name="status"),
        CheckConstraint("status = 'active' OR kind = 'customer'", name="platform_active"),
        CheckConstraint("status = 'active' OR status_reason IS NOT NULL", name="reason"),
        CheckConstraint("idle_minutes BETWEEN 5 AND 60", name="idle"),
        CheckConstraint("max_session_minutes BETWEEN 30 AND 720", name="max_session"),
    )
    kind: Mapped[str] = mapped_column(default="customer")
    slug: Mapped[str] = mapped_column(unique=True)
    name: Mapped[str]
    status: Mapped[str] = mapped_column(default="active")
    status_reason: Mapped[str | None]
    logo_file_key: Mapped[str | None]
    default_language: Mapped[str] = mapped_column(default="en")
    time_zone: Mapped[str] = mapped_column(default="Asia/Kolkata")
    google_enabled: Mapped[bool] = mapped_column(default=True)
    google_domains: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    idle_minutes: Mapped[int] = mapped_column(default=60)
    max_session_minutes: Mapped[int] = mapped_column(default=720)


class School(Identified, Tenant, Timestamps, Base):
    __tablename__ = "schools"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "name"),
        CheckConstraint("status IN ('active','suspended','inactive')", name="status"),
    )
    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    name: Mapped[str]
    status: Mapped[str] = mapped_column(default="active")
    status_reason: Mapped[str | None]


class Campus(Identified, Tenant, Timestamps, Base):
    __tablename__ = "campuses"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        # Lets a role assignment prove that its campus belongs to its school.
        UniqueConstraint("organization_id", "school_id", "id"),
        UniqueConstraint("organization_id", "school_id", "name"),
        tenant_fk("school_id", "schools"),
        CheckConstraint("status IN ('active','inactive')", name="status"),
    )
    school_id: Mapped[UUID]
    name: Mapped[str]
    location: Mapped[str | None]
    status: Mapped[str] = mapped_column(default="active")
