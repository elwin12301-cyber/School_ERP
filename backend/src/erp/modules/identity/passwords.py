"""Password storage and rules (FR-014)."""

from datetime import datetime
from functools import lru_cache
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy.orm import Session

from erp.adapters import password_check
from erp.core import clock
from erp.core.errors import invalid
from erp.core.tenancy import current_organization
from erp.modules.identity.models import PasswordCredential, User

# OWASP minimum for Argon2id. Raise after measuring on the production server.
hasher = PasswordHasher(time_cost=2, memory_cost=19 * 1024, parallelism=1)


@lru_cache
def _decoy() -> str:
    return hasher.hash("decoy used so that unknown users take as long as known ones")


def _matches(stored: str, password: str) -> bool:
    try:
        return hasher.verify(stored, password)
    except VerificationError, InvalidHashError:
        return False


def get(db: Session, user_id: UUID) -> PasswordCredential | None:
    return db.get(PasswordCredential, (current_organization(db), user_id))


def verify(db: Session, user_id: UUID | None, password: str) -> bool:
    """Do the same amount of work whether or not the user or password exists."""
    credential = get(db, user_id) if user_id else None
    if credential is None:
        _matches(_decoy(), password)
        return False
    if not _matches(credential.hash, password):
        return False
    if credential.expires_at and clock.now() >= credential.expires_at:
        return False
    if hasher.check_needs_rehash(credential.hash):
        credential.hash = hasher.hash(password)
    return True


def check_new(password: str, user: User, field: str = "new_password") -> None:
    lowered = password.lower()
    personal = [user.username.lower()]
    if user.email:
        personal.append(user.email.lower())
    if lowered in personal or password_check.is_known(password):
        raise invalid(field, "known_password")


def save(
    db: Session,
    user: User,
    password: str,
    *,
    must_change: bool = False,
    expires_at: datetime | None = None,
) -> None:
    credential = get(db, user.id)
    if credential is None:
        credential = PasswordCredential(
            organization_id=user.organization_id, user_id=user.id, hash=""
        )
        db.add(credential)
    credential.hash = hasher.hash(password)
    credential.must_change = must_change
    credential.expires_at = expires_at
    db.flush()
