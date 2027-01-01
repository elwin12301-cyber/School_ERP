"""Limits on guessing passwords and codes (FR-015).

Unknown usernames are counted in the same way as real ones, so a block does not reveal who exists.
"""

from datetime import timedelta
from uuid import UUID, uuid7

from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from erp.core import clock
from erp.core.errors import AppError
from erp.core.tenancy import current_organization
from erp.modules.identity.models import SignInAttempt
from erp.modules.identity.tokens import hash_token

WINDOW = timedelta(minutes=15)
MAX_FAILURES = 5
# A whole school may share one address, so only failures on many different accounts count.
MAX_ACCOUNTS_PER_ADDRESS = 10
SLOW_INTERVAL = timedelta(seconds=10)


def key(identifier: str) -> bytes:
    return hash_token(identifier.strip().lower())


def check(db: Session, identifier: str, ip: str) -> None:
    hashed = key(identifier)
    # One attempt at a time per account, so parallel guesses cannot pass the limit together.
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"),
        {"k": f"{current_organization(db)}:{hashed.hex()}"},
    )
    now = clock.now()
    recent = db.execute(
        select(SignInAttempt.created_at, SignInAttempt.succeeded)
        .where(
            SignInAttempt.identifier_hash == hashed,
            SignInAttempt.created_at > now - 2 * WINDOW,
        )
        .order_by(SignInAttempt.created_at.desc())
        .limit(MAX_FAILURES)
    ).all()
    if len(recent) == MAX_FAILURES and not any(r.succeeded for r in recent):
        newest, oldest = recent[0].created_at, recent[-1].created_at
        if newest - oldest <= WINDOW and now < newest + WINDOW:
            raise AppError(429, "account_blocked")
    check_address(db, ip)


def check_address(db: Session, ip: str) -> None:
    """Slow down an address that failed with many different accounts or codes."""
    now = clock.now()
    failed_here = (
        SignInAttempt.ip_address == ip,
        SignInAttempt.succeeded.is_(False),
        SignInAttempt.created_at > now - WINDOW,
    )
    accounts, latest = db.execute(
        select(
            func.count(func.distinct(SignInAttempt.identifier_hash)),
            func.max(SignInAttempt.created_at),
        ).where(*failed_here)
    ).one()
    if accounts >= MAX_ACCOUNTS_PER_ADDRESS and latest and now < latest + SLOW_INTERVAL:
        raise AppError(429, "too_many_attempts")


def record(
    db: Session, identifier: str, user_id: UUID | None, ip: str, device: str, succeeded: bool
) -> bool:
    """Save an attempt. Returns True when this failure is the one that starts a block."""
    hashed = key(identifier)
    now = clock.now()
    db.add(
        SignInAttempt(
            id=uuid7(),
            organization_id=current_organization(db),
            identifier_hash=hashed,
            user_id=user_id,
            ip_address=ip,
            device_label=device,
            succeeded=succeeded,
            created_at=now,
        )
    )
    db.flush()
    if succeeded:
        return False
    recent = db.execute(
        select(SignInAttempt.succeeded)
        .where(SignInAttempt.identifier_hash == hashed, SignInAttempt.created_at > now - WINDOW)
        .order_by(SignInAttempt.created_at.desc())
        .limit(MAX_FAILURES)
    ).scalars()
    results = list(recent)
    return len(results) == MAX_FAILURES and not any(results)


def clear(db: Session, identifier: str) -> None:
    """After a completed reset, earlier failures no longer count."""
    db.execute(
        delete(SignInAttempt).where(
            SignInAttempt.identifier_hash == key(identifier), SignInAttempt.succeeded.is_(False)
        )
    )
