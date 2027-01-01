from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from erp.core.database import Base, Identified, Tenant, Timestamps, tenant_fk


class Permission(Base):
    """Global reference data, maintained by migrations."""

    __tablename__ = "permissions"
    code: Mapped[str] = mapped_column(primary_key=True)
    description: Mapped[str]
    is_admin: Mapped[bool]
    highest_scope: Mapped[str]
    organization_only: Mapped[bool]


class Role(Identified, Tenant, Timestamps, Base):
    __tablename__ = "roles"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "name"),
        UniqueConstraint("organization_id", "standard_key"),
        CheckConstraint("status IN ('active','inactive')", name="status"),
    )
    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    name: Mapped[str]
    description: Mapped[str] = mapped_column(default="")
    standard_key: Mapped[str | None]
    status: Mapped[str] = mapped_column(default="active")


class RolePermission(Base):
    __tablename__ = "role_permissions"
    __table_args__ = (tenant_fk("role_id", "roles"),)
    organization_id: Mapped[UUID] = mapped_column(primary_key=True)
    role_id: Mapped[UUID] = mapped_column(primary_key=True)
    permission_code: Mapped[str] = mapped_column(ForeignKey("permissions.code"), primary_key=True)


class RoleAssignment(Identified, Tenant, Timestamps, Base):
    __tablename__ = "role_assignments"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "user_id",
            "role_id",
            "school_id",
            "campus_id",
            name="uq_role_assignments_grant",
            postgresql_nulls_not_distinct=True,
        ),
        # Guardians cannot hold a role. The database refuses it, whatever the program does.
        ForeignKeyConstraint(
            ["organization_id", "user_id", "user_kind"],
            ["users.organization_id", "users.id", "users.kind"],
            name="fk_role_assignments_user",
        ),
        CheckConstraint("user_kind = 'staff'", name="user_kind"),
        tenant_fk("role_id", "roles"),
        tenant_fk("school_id", "schools"),
        ForeignKeyConstraint(
            ["organization_id", "school_id", "campus_id"],
            ["campuses.organization_id", "campuses.school_id", "campuses.id"],
        ),
        CheckConstraint(
            "(scope_type = 'organization' AND school_id IS NULL AND campus_id IS NULL)"
            " OR (scope_type = 'school' AND school_id IS NOT NULL AND campus_id IS NULL)"
            " OR (scope_type = 'campus' AND school_id IS NOT NULL AND campus_id IS NOT NULL)",
            name="scope",
        ),
        Index("ix_role_assignments_user", "organization_id", "user_id"),
    )
    user_id: Mapped[UUID]
    user_kind: Mapped[str] = mapped_column(default="staff", server_default="staff")
    role_id: Mapped[UUID]
    scope_type: Mapped[str]
    school_id: Mapped[UUID | None]
    campus_id: Mapped[UUID | None]
    assigned_by: Mapped[UUID | None]
