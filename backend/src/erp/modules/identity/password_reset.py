"""Recovering access (FR-016, FR-017)."""

from erp.core import clock, jobs
from erp.core.errors import conflict
from erp.core.request_context import Context
from erp.modules.access import public as access
from erp.modules.audit.public import Event, record
from erp.modules.identity import accounts, guessing_limits, passwords, sessions, user_tokens
from erp.modules.identity.models import User
from erp.modules.identity.sign_in import actor_for
from erp.modules.identity.tokens import hash_token


def request(ctx: Context, identifier: str) -> None:
    """Behaves the same for every identifier. The worker decides whether to send anything."""
    user = accounts.find(ctx.db, identifier)
    jobs.enqueue(ctx.db, "send_password_reset", {"user_id": str(user.id) if user else None})
    if user:
        school = access.home_school(ctx.db, user.id)
        ctx.record(Event("password.reset_requested", "success", "user", user.id, school))


def complete(ctx: Context, token: str, password: str) -> None:
    row, user = user_tokens.find(ctx.db, hash_token(token), "password_reset")
    if user.status != "active":
        raise conflict("access_reset_unavailable")
    passwords.check_new(password, user)
    passwords.save(ctx.db, user, password)
    row.used_at = clock.now()
    sessions.end(ctx.db, "password_reset", user_id=user.id)
    guessing_limits.clear(ctx.db, user.username)
    school = access.home_school(ctx.db, user.id)
    record(
        ctx.db, actor_for(ctx, user), Event("password.reset", "success", "user", user.id, school)
    )


def by_administrator(ctx: Context, user: User) -> str | None:
    """Send a reset link, or return a temporary password if there is no verified email address."""
    access.require_authority(ctx.db, ctx.grants, "user.reset_access", ctx.user.id, user.id)
    if user.status == "active" and user.email and user.email_verified_at:
        jobs.enqueue(ctx.db, "send_password_reset", {"user_id": str(user.id)})
        method, temporary = "email", None
    elif user.status == "active" or (user.status == "invited" and not user.email):
        temporary = accounts.issue_temporary_password(ctx.db, user)
        sessions.end(ctx.db, "password_reset", user_id=user.id)
        guessing_limits.clear(ctx.db, user.username)
        method = "temporary_password"
    else:
        raise conflict("access_reset_unavailable")
    ctx.record(
        Event(
            "password.admin_reset",
            "success",
            "user",
            user.id,
            access.home_school(ctx.db, user.id),
            new={"method": method},
            person=user.full_name,
        )
    )
    return temporary
