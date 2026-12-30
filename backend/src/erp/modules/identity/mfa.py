"""Authenticator codes and recovery codes (FR-021)."""

import secrets
from uuid import UUID, uuid7

import pyotp
from cryptography.fernet import Fernet, MultiFernet
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from erp.core import clock
from erp.core.settings import get_settings
from erp.core.tenancy import current_organization
from erp.modules.identity.models import RecoveryCode, TotpCredential
from erp.modules.identity.tokens import hash_token

ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # no easily confused characters
STEP = 30


def cipher() -> MultiFernet:
    return MultiFernet([Fernet(k) for k in get_settings().fernet_keys()])


def _credential(db: Session, user_id: UUID, *, lock: bool = False) -> TotpCredential | None:
    query = select(TotpCredential).where(TotpCredential.user_id == user_id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    return db.scalars(query).one_or_none()


def _matching_step(secret: str, code: str) -> int | None:
    """Accept the current code and one either side, to allow for clock differences."""
    now = int(clock.now().timestamp()) // STEP
    totp = pyotp.TOTP(secret)
    for step in (now, now - 1, now + 1):
        if secrets.compare_digest(totp.at(step * STEP), code):
            return step
    return None


def start(db: Session, user_id: UUID) -> str:
    """Create a secret that stays pending. An existing authenticator works until it is replaced."""
    secret = pyotp.random_base32()
    credential = _credential(db, user_id)
    if credential is None:
        credential = TotpCredential(organization_id=current_organization(db), user_id=user_id)
        db.add(credential)
    credential.pending_secret = cipher().encrypt(secret.encode())
    db.flush()
    return secret


def confirm(db: Session, user_id: UUID, code: str) -> bool:
    credential = _credential(db, user_id, lock=True)
    if credential is None or credential.pending_secret is None:
        return False
    secret = cipher().decrypt(credential.pending_secret).decode()
    step = _matching_step(secret, code.replace(" ", ""))
    if step is None:
        return False
    credential.encrypted_secret = credential.pending_secret
    credential.pending_secret = None
    credential.confirmed_at = clock.now()
    credential.last_used_step = step
    db.flush()
    return True


def verify(db: Session, user_id: UUID, code: str) -> str | None:
    """Return 'authenticator' or 'recovery_code' if the code is right. Each code works once."""
    credential = _credential(db, user_id, lock=True)
    if credential is None or credential.confirmed_at is None or not credential.encrypted_secret:
        return None
    normal = code.replace(" ", "").replace("-", "").lower()
    if normal.isdigit() and len(normal) == 6:
        secret = cipher().decrypt(credential.encrypted_secret).decode()
        step = _matching_step(secret, normal)
        if step is None or step <= (credential.last_used_step or 0):
            return None
        credential.last_used_step = step
        db.flush()
        return "authenticator"
    used = db.execute(
        update(RecoveryCode)
        .where(
            RecoveryCode.user_id == user_id,
            RecoveryCode.code_hash == hash_token(normal),
            RecoveryCode.used_at.is_(None),
        )
        .values(used_at=clock.now())
        .returning(RecoveryCode.id)
        .execution_options(synchronize_session=False)
    ).all()
    return "recovery_code" if used else None


def new_recovery_codes(db: Session, user_id: UUID) -> list[str]:
    db.execute(delete(RecoveryCode).where(RecoveryCode.user_id == user_id))
    codes = ["".join(secrets.choice(ALPHABET) for _ in range(12)) for _ in range(10)]
    for code in codes:
        db.add(
            RecoveryCode(
                id=uuid7(),
                organization_id=current_organization(db),
                user_id=user_id,
                code_hash=hash_token(code),
            )
        )
    db.flush()
    return ["-".join((c[:4], c[4:8], c[8:])) for c in codes]


def remove(db: Session, user_id: UUID) -> None:
    db.execute(delete(RecoveryCode).where(RecoveryCode.user_id == user_id))
    db.execute(delete(TotpCredential).where(TotpCredential.user_id == user_id))
