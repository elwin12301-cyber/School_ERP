"""Inviting staff and activating accounts (FR-011)."""

from erp.core import clock
from erp.core.errors import AppError, conflict
from erp.core.request_context import Context
from erp.modules.access import public as access
from erp.modules.audit.public import Event, record
from erp.modules.identity import accounts, passwords, sign_in, user_tokens
from erp.modules.identity.models import User
from erp.modules.identity.tokens import hash_token


def _event(ctx: Context, action: str, user: User) -> Event:
    school = access.home_school(ctx.db, user.id)
    return Event(action, "success", "user", user.id, school, person=user.full_name)


def resend(ctx: Context, user: User) -> None:
    if user.status != "invited" or not user.email:
        raise conflict("status_conflict")
    user_tokens.revoke(ctx.db, user, "invitation")
    accounts.request_invitation(ctx.db, user.id)
    ctx.record(_event(ctx, "invitation.requested", user))


def revoke(ctx: Context, user: User) -> None:
    if user.status != "invited":
        raise conflict("status_conflict")
    user_tokens.revoke(ctx.db, user, "invitation")
    user.status = "inactive"
    ctx.record(_event(ctx, "invitation.revoked", user))


def activate(ctx: Context, token_hash: bytes, method: str, password: str | None = None) -> User:
    token, user = user_tokens.find(ctx.db, token_hash, "invitation")
    if user.status != "invited":
        raise AppError(400, "invalid_link")
    if password is not None:
        passwords.check_new(password, user)
        passwords.save(ctx.db, user, password)
    now = clock.now()
    token.used_at = now
    user.status = "active"
    if token.email and user.email and token.email.lower() == user.email.lower():
        user.email_verified_at = now
    ctx.db.flush()
    event = _event(ctx, "invitation.accepted", user)
    record(
        ctx.db,
        sign_in.actor_for(ctx, user),
        Event(event.action, "success", "user", user.id, event.school_id, new={"method": method}),
    )
    return user


def accept_with_password(ctx: Context, token: str, password: str) -> None:
    user = activate(ctx, hash_token(token), "password", password)
    sign_in.begin(ctx, user, "password")
