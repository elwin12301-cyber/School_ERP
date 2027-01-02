"""What other modules may use from identity."""

from collections.abc import Collection
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from erp.modules.identity import passwords, sessions, user_tokens
from erp.modules.identity.accounts import active_ids, request_invitation, search_active
from erp.modules.identity.accounts import create as _create
from erp.modules.identity.mfa import cipher
from erp.modules.identity.models import RecoveryCode, TotpCredential, User
from erp.modules.identity.sessions import SessionInfo, UserInfo, organization_of, user_info
from erp.modules.identity.sessions import load as load_session

if TYPE_CHECKING:
    from erp.modules.access.policy import Grants

__all__ = [
    "SessionInfo",
    "UserInfo",
    "active_ids",
    "cipher",
    "create_user",
    "end_account",
    "end_sessions",
    "get_users",
    "load_session",
    "organization_of",
    "remove_mfa",
    "request_invitation",
    "required_steps",
    "search_active",
]


def required_steps(db: Session, session: SessionInfo, user: UserInfo, grants: Grants) -> list[str]:
    """What must happen before a sign-in is complete.

    Worked out on every request, so someone who is given an administrative role while signed in has
    to set up MFA before using it.
    """
    steps = []
    if session.stage == "mfa_required":
        steps.append("verify_mfa")
    credential = passwords.get(db, user.id)
    if credential is not None and credential.must_change:
        steps.append("change_password")
    if grants.administrative and not user.mfa_enabled:
        steps.append("enrol_mfa")
    return steps


def create_user(db: Session, full_name: str, username: str, email: str | None) -> UUID:
    return _create(db, full_name, username, email).id


def get_users(db: Session, ids: Collection[UUID]) -> dict[UUID, UserInfo]:
    rows = db.execute(
        select(User, TotpCredential.confirmed_at)
        .outerjoin(TotpCredential, TotpCredential.user_id == User.id)
        .where(User.id.in_(ids))
    )
    return {user.id: user_info(user, confirmed is not None) for user, confirmed in rows}


def active_staff(db: Session, ids: Collection[UUID]) -> list[UserInfo]:
    """The accounts among these that belong to working staff, by name."""
    found = get_users(db, ids).values()
    return sorted(
        (u for u in found if u.kind == "staff" and u.status == "active"),
        key=lambda u: u.full_name.casefold(),
    )


def end_account(db: Session, user_id: UUID) -> bool:
    """Stop an account from signing in. False when it was stopped already."""
    user = db.get_one(User, user_id)
    if user.status == "inactive":
        return False
    user.status = "inactive"
    db.flush()
    sessions.end(db, "deactivated", user_id=user_id)
    for purpose in ("password_reset", "email_verification", "invitation"):
        user_tokens.revoke(db, user, purpose)
    return True


def end_sessions(db: Session, reason: str, user_id: UUID | None = None) -> int:
    return sessions.end(db, reason, user_id=user_id)


def remove_mfa(db: Session, user_id: UUID) -> None:
    """Uses only the columns that platform administration is allowed to read."""
    db.execute(delete(RecoveryCode).where(RecoveryCode.user_id == user_id))
    db.execute(delete(TotpCredential).where(TotpCredential.user_id == user_id))
    sessions.end(db, "mfa_reset", user_id=user_id)
