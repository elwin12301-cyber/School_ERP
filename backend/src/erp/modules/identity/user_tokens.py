"""Single-use links sent by email, and codes in printed letters. Only their hashes are kept."""

from datetime import timedelta
from uuid import uuid7

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from erp.core import clock
from erp.core.errors import AppError
from erp.modules.identity.models import User, UserToken
from erp.modules.identity.tokens import hash_token, new_token

LIFETIMES = {
    "invitation": timedelta(days=7),
    "password_reset": timedelta(minutes=30),
    "email_verification": timedelta(hours=24),
    "guardian_letter": timedelta(days=7),
}


def revoke(db: Session, user: User, purpose: str) -> None:
    db.execute(
        update(UserToken)
        .where(
            UserToken.user_id == user.id,
            UserToken.purpose == purpose,
            UserToken.used_at.is_(None),
            UserToken.revoked_at.is_(None),
        )
        .values(revoked_at=clock.now())
        .execution_options(synchronize_session=False)
    )


def issue(
    db: Session, user: User, purpose: str, email: str | None, token: str | None = None
) -> str:
    revoke(db, user, purpose)
    token = token or new_token()
    now = clock.now()
    db.add(
        UserToken(
            id=uuid7(),
            organization_id=user.organization_id,
            user_id=user.id,
            purpose=purpose,
            token_hash=hash_token(token),
            email=email,
            created_at=now,
            expires_at=now + LIFETIMES[purpose],
        )
    )
    db.flush()
    return token


def find(db: Session, token_hash: bytes, purpose: str) -> tuple[UserToken, User]:
    """The valid token and its user. The row lock makes two simultaneous uses impossible."""
    row = db.execute(
        select(UserToken, User)
        .join(User, User.id == UserToken.user_id)
        .where(UserToken.token_hash == token_hash, UserToken.purpose == purpose)
        .with_for_update()
    ).one_or_none()
    if row is not None:
        token, user = row
        if token.used_at is None and token.revoked_at is None and clock.now() < token.expires_at:
            return token, user
    raise AppError(400, "invalid_link")
