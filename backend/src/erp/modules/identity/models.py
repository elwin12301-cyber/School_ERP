from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from erp.core.database import Base, Identified, Tenant, Timestamps, tenant_fk


class User(Identified, Tenant, Timestamps, Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "id", "kind"),
        Index("uq_users_username", "organization_id", text("lower(username)"), unique=True),
        Index("uq_users_email", "organization_id", text("lower(email)"), unique=True),
        CheckConstraint("status IN ('invited','active','inactive')", name="status"),
        CheckConstraint("position('@' in username) = 0", name="username"),
        CheckConstraint("kind IN ('staff','guardian')", name="kind"),
    )
    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    # Never changes (migration 0019). Guardians cannot hold a role.
    kind: Mapped[str] = mapped_column(default="staff", server_default="staff")
    full_name: Mapped[str]
    username: Mapped[str]
    email: Mapped[str | None]
    email_verified_at: Mapped[datetime | None]
    status: Mapped[str] = mapped_column(default="invited")
    language: Mapped[str | None]


class Session(Identified, Tenant, Base):
    __tablename__ = "sessions"
    __table_args__ = (
        tenant_fk("user_id", "users"),
        CheckConstraint("stage IN ('mfa_required','setup_required','full')", name="stage"),
        Index("ix_sessions_user", "organization_id", "user_id"),
    )
    user_id: Mapped[UUID]
    token_hash: Mapped[bytes] = mapped_column(unique=True)
    stage: Mapped[str]
    method: Mapped[str]
    created_at: Mapped[datetime]
    last_seen_at: Mapped[datetime]
    reauthenticated_at: Mapped[datetime | None]
    expires_at: Mapped[datetime]
    ended_at: Mapped[datetime | None]
    end_reason: Mapped[str | None]
    ip_address: Mapped[str]
    device_label: Mapped[str]


class PasswordCredential(Timestamps, Base):
    __tablename__ = "password_credentials"
    __table_args__ = (tenant_fk("user_id", "users"),)
    organization_id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    hash: Mapped[str]
    must_change: Mapped[bool] = mapped_column(default=False)
    expires_at: Mapped[datetime | None]


class TotpCredential(Timestamps, Base):
    __tablename__ = "totp_credentials"
    __table_args__ = (tenant_fk("user_id", "users"),)
    organization_id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    encrypted_secret: Mapped[bytes | None]
    pending_secret: Mapped[bytes | None]  # replaces the secret above once confirmed
    confirmed_at: Mapped[datetime | None]
    last_used_step: Mapped[int | None]


class RecoveryCode(Identified, Tenant, Base):
    __tablename__ = "recovery_codes"
    __table_args__ = (
        tenant_fk("user_id", "users"),
        Index("ix_recovery_codes_user", "organization_id", "user_id"),
    )
    user_id: Mapped[UUID]
    code_hash: Mapped[bytes]
    used_at: Mapped[datetime | None]


class UserToken(Identified, Tenant, Base):
    __tablename__ = "user_tokens"
    __table_args__ = (
        tenant_fk("user_id", "users"),
        CheckConstraint(
            "purpose IN ('invitation','password_reset','email_verification','guardian_letter')",
            name="purpose",
        ),
        Index("ix_user_tokens_user", "organization_id", "user_id", "purpose"),
    )
    user_id: Mapped[UUID]
    purpose: Mapped[str]
    token_hash: Mapped[bytes] = mapped_column(unique=True)
    email: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    expires_at: Mapped[datetime]
    used_at: Mapped[datetime | None]
    revoked_at: Mapped[datetime | None]
    wrong_tries: Mapped[int] = mapped_column(default=0, server_default="0")


class SignInAttempt(Identified, Tenant, Base):
    __tablename__ = "sign_in_attempts"
    __table_args__ = (
        Index("ix_sign_in_attempts_identifier", "organization_id", "identifier_hash", "created_at"),
        Index("ix_sign_in_attempts_ip", "organization_id", "ip_address", "created_at"),
        Index("ix_sign_in_attempts_user", "organization_id", "user_id", "created_at"),
        tenant_fk("user_id", "users"),
    )
    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    identifier_hash: Mapped[bytes]
    user_id: Mapped[UUID | None]
    ip_address: Mapped[str]
    device_label: Mapped[str]
    succeeded: Mapped[bool]
    created_at: Mapped[datetime]


class GoogleLink(Timestamps, Base):
    __tablename__ = "google_links"
    __table_args__ = (
        tenant_fk("user_id", "users"),
        UniqueConstraint("organization_id", "google_sub"),
    )
    organization_id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    google_sub: Mapped[str]
    email_at_link: Mapped[str]


class GoogleFlow(Identified, Tenant, Base):
    __tablename__ = "google_flows"
    __table_args__ = (
        tenant_fk("user_id", "users"),
        CheckConstraint(
            "purpose IN ('sign_in','link','reauthenticate','accept_invitation')", name="purpose"
        ),
    )
    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    user_id: Mapped[UUID | None]
    session_id: Mapped[UUID | None]
    invitation_hash: Mapped[bytes | None]
    purpose: Mapped[str]
    state_hash: Mapped[bytes] = mapped_column(unique=True)
    browser_hash: Mapped[bytes]
    encrypted_verifier: Mapped[bytes]
    nonce: Mapped[str]
    handoff_hash: Mapped[bytes | None] = mapped_column(unique=True)
    verified_claims: Mapped[dict[str, Any] | None]
    expires_at: Mapped[datetime]
    returned_at: Mapped[datetime | None]
    used_at: Mapped[datetime | None]


class KnownDevice(Identified, Tenant, Base):
    __tablename__ = "known_devices"
    __table_args__ = (
        tenant_fk("user_id", "users"),
        UniqueConstraint("organization_id", "user_id", "device_hash"),
    )
    user_id: Mapped[UUID]
    device_hash: Mapped[bytes]
    first_seen_at: Mapped[datetime]
    last_seen_at: Mapped[datetime]
