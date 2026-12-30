"""Email jobs. Tokens are created here, when the message is sent."""

from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from erp.adapters import email
from erp.core import clock, jobs
from erp.core.settings import get_settings
from erp.modules.identity import user_tokens
from erp.modules.identity.models import User, UserToken
from erp.modules.organizations import public as organizations

RESETS_PER_15_MINUTES = 3


def _send(db: Session, user: User, template: str, to: str, path: str = "", **values: str) -> None:
    organization = organizations.current(db)
    if path:
        # After '#', the token is never sent to a server or written to its logs.
        values["link"] = f"{get_settings().organization_url(organization.slug)}{path}"
    email.send(
        to,
        template,
        user.language or organization.default_language,
        organization.slug,
        name=user.full_name,
        username=user.username,
        organization=organization.name,
        **values,
    )


def _user(db: Session, payload: dict[str, Any]) -> User | None:
    value = payload.get("user_id")
    return db.get(User, UUID(value)) if value else None


@jobs.handler("send_invitation")
def send_invitation(db: Session, payload: dict[str, Any]) -> None:
    user = _user(db, payload)
    if user and user.email and user.status == "invited":
        token = user_tokens.issue(db, user, "invitation", user.email)
        _send(db, user, "invitation", user.email, f"/invitation#token={token}")


@jobs.handler("send_password_reset")
def send_password_reset(db: Session, payload: dict[str, Any]) -> None:
    user = _user(db, payload)
    if not (user and user.email and user.email_verified_at and user.status == "active"):
        return
    recent = db.execute(
        select(func.count())
        .select_from(UserToken)
        .where(
            UserToken.user_id == user.id,
            UserToken.purpose == "password_reset",
            UserToken.created_at > clock.now() - timedelta(minutes=15),
        )
    ).scalar_one()
    if recent < RESETS_PER_15_MINUTES:
        token = user_tokens.issue(db, user, "password_reset", user.email)
        _send(db, user, "password_reset", user.email, f"/reset-password#token={token}")


@jobs.handler("send_email_verification")
def send_email_verification(db: Session, payload: dict[str, Any]) -> None:
    user = _user(db, payload)
    if user and user.status == "active":
        address = str(payload["email"])
        token = user_tokens.issue(db, user, "email_verification", address)
        _send(db, user, "email_verification", address, f"/verify-email#token={token}")


@jobs.handler("send_notice")
def send_notice(db: Session, payload: dict[str, Any]) -> None:
    user = _user(db, payload)
    if user and user.email and user.email_verified_at:
        _send(db, user, str(payload["template"]), user.email, device=str(payload.get("device", "")))


def notify(db: Session, user_id: UUID, template: str, device: str = "") -> None:
    jobs.enqueue(
        db, "send_notice", {"user_id": str(user_id), "template": template, "device": device}
    )
