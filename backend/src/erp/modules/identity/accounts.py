"""Creating and finding user accounts."""

import secrets
from collections.abc import Collection
from datetime import timedelta
from uuid import UUID, uuid7

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from erp.core import clock, jobs
from erp.core.tenancy import current_organization
from erp.modules.identity import passwords
from erp.modules.identity.mfa import ALPHABET
from erp.modules.identity.models import GoogleLink, User

TEMPORARY = timedelta(hours=72)


def find(db: Session, identifier: str) -> User | None:
    """By username, or by verified email address. Usernames never contain @."""
    wanted = identifier.strip().lower()
    return db.scalars(
        select(User).where(
            or_(
                func.lower(User.username) == wanted,
                (func.lower(User.email) == wanted) & User.email_verified_at.is_not(None),
            )
        )
    ).one_or_none()


def create(
    db: Session, full_name: str, username: str, email: str | None, kind: str = "staff"
) -> User:
    user = User(
        id=uuid7(),
        organization_id=current_organization(db),
        kind=kind,
        full_name=full_name.strip(),
        username=username.strip(),
        email=email.strip() if email else None,
        status="invited",
    )
    db.add(user)
    db.flush()
    return user


def issue_temporary_password(db: Session, user: User) -> str:
    """For staff without a verified email address. Shown once, and must be changed at sign-in."""
    raw = "".join(secrets.choice(ALPHABET) for _ in range(16))
    password = "-".join(raw[i : i + 4] for i in range(0, 16, 4))
    passwords.save(db, user, password, must_change=True, expires_at=clock.now() + TEMPORARY)
    return password


def request_invitation(db: Session, user_id: UUID) -> None:
    jobs.enqueue(db, "send_invitation", {"user_id": str(user_id)})


def search_active(
    db: Session, ids: Collection[UUID], q: str | None, limit: int
) -> list[tuple[UUID, str, str]]:
    """Active people among `ids`, by name: id, full name and username."""
    query = select(User.id, User.full_name, User.username).where(
        User.id.in_(ids), User.status == "active", User.kind == "staff"
    )
    if q:
        term = "%" + q.lower().replace("\\", r"\\").replace("%", r"\%").replace("_", r"\_") + "%"
        query = query.where(
            or_(func.lower(User.full_name).like(term), func.lower(User.username).like(term))
        )
    query = query.order_by(func.lower(User.full_name), User.id).limit(limit)
    return list(db.execute(query).tuples())


def active_ids(db: Session, ids: Collection[UUID]) -> set[UUID]:
    return set(db.scalars(select(User.id).where(User.id.in_(ids), User.status == "active")))


def can_sign_in(db: Session, user_id: UUID) -> bool:
    linked = db.scalars(select(GoogleLink.user_id).where(GoogleLink.user_id == user_id)).first()
    return linked is not None or passwords.get(db, user_id) is not None
