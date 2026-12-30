"""A user's own details, password and proof of identity (FR-024)."""

from sqlalchemy import func, select

from erp.core import clock, jobs
from erp.core.errors import AppError, conflict, invalid
from erp.core.request_context import Context
from erp.modules.access import public as access
from erp.modules.audit.public import Event, changes, record
from erp.modules.identity import (
    guessing_limits,
    passwords,
    sessions,
    sign_in,
    user_tokens,
)
from erp.modules.identity.models import User
from erp.modules.identity.tokens import hash_token


def own_event(ctx: Context, action: str, **values: object) -> Event:
    school = access.home_school(ctx.db, ctx.user.id)
    return Event(action, "success", "user", ctx.user.id, school, new=values or None)


def reauthenticate(ctx: Context, password: str | None, code: str | None) -> None:
    user = ctx.db.get_one(User, ctx.user.id)
    if not password:
        raise invalid("password", "required")
    if ctx.user.mfa_enabled and not code:
        raise invalid("code", "required")
    guessing_limits.check(ctx.db, user.username, ctx.ip)
    if not passwords.verify(ctx.db, user.id, password):
        raise sign_in.failed(ctx, user.username, user, "invalid_credentials", "password")
    if ctx.user.mfa_enabled and code:
        sign_in.check_code(ctx, user, code)
    sessions.confirm_identity(ctx.db, ctx.signed_in.id)


def change_password(ctx: Context, password: str) -> None:
    steps = ctx.steps
    if "verify_mfa" in steps:
        raise AppError(403, "sign_in_incomplete")
    if "change_password" not in steps:
        ctx.require_confirmation()
    user = ctx.db.get_one(User, ctx.user.id)
    if passwords.verify(ctx.db, user.id, password):
        raise invalid("new_password", "same_password")
    passwords.check_new(password, user)
    passwords.save(ctx.db, user, password)
    if user.status == "invited":  # first use of a temporary password
        user.status = "active"
        ctx.record(own_event(ctx, "invitation.accepted", method="temporary_password"))
    sessions.end(ctx.db, "password_changed", user_id=user.id, except_id=ctx.signed_in.id)
    ctx.record(own_event(ctx, "password.changed"))
    sign_in.advance(ctx)


def update(ctx: Context, values: dict[str, str | None]) -> None:
    user = ctx.db.get_one(User, ctx.user.id)
    before = {"full_name": user.full_name, "language": user.language, "email": user.email}
    if values.get("full_name"):
        user.full_name = str(values["full_name"]).strip()
    if values.get("language"):
        user.language = values["language"]
    if "email" in values:
        address = values["email"]
        if address is None or address.lower() != (user.email or "").lower():
            ctx.require_confirmation()
        if address is None:
            user.email = None
            user.email_verified_at = None
        elif address.lower() != (user.email or "").lower() or not user.email_verified_at:
            _ensure_free(ctx, address, user)
            # The address is saved only once the user proves they receive its messages.
            jobs.enqueue(
                ctx.db, "send_email_verification", {"user_id": str(user.id), "email": address}
            )
    ctx.db.flush()
    after = {"full_name": user.full_name, "language": user.language, "email": user.email}
    old, new = changes(before, after)
    if new:
        school = access.home_school(ctx.db, user.id)
        ctx.record(Event("user.updated", "success", "user", user.id, school, old=old, new=new))
    ctx.current_user = sessions.user_info(user, ctx.user.mfa_enabled)


def _ensure_free(ctx: Context, address: str, user: User) -> None:
    taken = ctx.db.execute(
        select(User.id).where(func.lower(User.email) == address.lower(), User.id != user.id)
    ).first()
    if taken:
        raise conflict("email_taken")


def verify_email(ctx: Context, token: str) -> None:
    row, user = user_tokens.find(ctx.db, hash_token(token), "email_verification")
    if not row.email or user.status != "active":
        raise AppError(400, "invalid_link")
    _ensure_free(ctx, row.email, user)
    old = user.email
    user.email = row.email
    user.email_verified_at = row.used_at = clock.now()
    ctx.db.flush()
    school = access.home_school(ctx.db, user.id)
    record(
        ctx.db,
        sign_in.actor_for(ctx, user),
        Event(
            "email.verified",
            "success",
            "user",
            user.id,
            school,
            old={"email": old},
            new={"email": row.email},
        ),
    )
