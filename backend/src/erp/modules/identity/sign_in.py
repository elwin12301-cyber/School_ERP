"""Signing in, and moving a sign-in through its remaining steps."""

from dataclasses import replace

from erp.core import clock, jobs
from erp.core.errors import AppError
from erp.core.request_context import Context
from erp.modules.access import public as access
from erp.modules.audit.public import Actor, ActorType, Event, record
from erp.modules.identity import accounts, devices, guessing_limits, mail, mfa, passwords, sessions
from erp.modules.identity import public as identity
from erp.modules.identity.models import User
from erp.modules.identity.sessions import device_label


def actor_for(ctx: Context, user: User) -> Actor:
    kind: ActorType = "platform" if ctx.organization.is_platform else "user"
    return Actor(kind, user.full_name, user.id, ctx.ip, ctx.request_id)


def failed(ctx: Context, identifier: str, user: User | None, code: str, reason: str) -> AppError:
    """Count a failure. The result is the same for unknown users."""
    blocked = guessing_limits.record(
        ctx.db, identifier, user.id if user else None, ctx.ip, device_label(ctx.user_agent), False
    )
    actor = actor_for(ctx, user) if user else ctx.actor
    school = access.home_school(ctx.db, user.id) if user else None
    target = user.id if user else None
    record(
        ctx.db,
        actor,
        Event("session.sign_in", "failed", "user", target, school, new={"reason": reason}),
    )
    if blocked:
        record(
            ctx.db,
            actor,
            Event("session.blocked", "denied", "user", target, school, new={"reason": reason}),
        )
        if user:
            mail.notify(ctx.db, user.id, "blocked")
    return AppError(401, code, keep=True)


def with_password(ctx: Context, identifier: str, password: str) -> None:
    user = accounts.find(ctx.db, identifier)
    # A user's email address and username share one limit.
    counted = user.username if user else identifier
    guessing_limits.check(ctx.db, counted, ctx.ip)
    correct = passwords.verify(ctx.db, user.id if user else None, password)
    if user is None or not correct or user.status == "inactive":
        raise failed(ctx, counted, user, "invalid_credentials", "password")
    if user.status == "invited":
        credential = passwords.get(ctx.db, user.id)
        if credential is None or not credential.must_change:
            raise failed(ctx, counted, user, "invalid_credentials", "password")
    guessing_limits.record(
        ctx.db, counted, user.id, ctx.ip, device_label(ctx.user_agent), succeeded=True
    )
    begin(ctx, user, "password")


def begin(ctx: Context, user: User, method: str) -> None:
    """Start a session after the first factor has been proved."""
    if ctx.session:  # signing in again replaces the session in this browser
        sessions.end(ctx.db, "replaced", session_id=ctx.session.id)
    info = identity.get_users(ctx.db, [user.id])[user.id]
    stage = "mfa_required" if info.mfa_enabled else "setup_required"
    token = sessions.create(
        ctx.db,
        user.id,
        ctx.organization,
        stage=stage,
        method=method,
        ip=ctx.ip,
        user_agent=ctx.user_agent,
    )
    found = sessions.load(ctx.db, token, ctx.organization)
    if found is None:
        raise AppError(401, "invalid_credentials")
    ctx.new_token = token
    ctx.session, ctx.current_user = found
    ctx.grants = access.load_grants(ctx.db, user.id)
    ctx.record(
        Event(
            "session.sign_in",
            target_type="user",
            target_id=user.id,
            school_id=access.home_school(ctx.db, user.id),
            new={"method": method},
        )
    )
    if not ctx.steps:
        advance(ctx)
    jobs.enqueue(ctx.db, "cleanup", {}, key=f"cleanup:{clock.now().date()}")
    # Nightly from then on; named here so that identity does not depend on admissions.
    jobs.enqueue(ctx.db, "admission_cleanup", {}, key=f"admission_cleanup:{clock.now().date()}")


def advance(ctx: Context, *, mfa_verified: bool = False) -> None:
    """After a step, give the session a new token and complete it if nothing remains."""
    session = ctx.signed_in
    if mfa_verified and session.stage == "mfa_required":
        session = ctx.session = replace(session, stage="setup_required")
    if session.stage == "mfa_required":
        return
    ctx.current_user = identity.get_users(ctx.db, [ctx.user.id])[ctx.user.id]
    stage = "setup_required" if ctx.steps else "full"
    was_full = session.stage == "full"
    ctx.new_token = sessions.advance(ctx.db, session.id, stage)
    ctx.session = replace(
        session,
        stage=stage,
        reauthenticated_at=clock.now() if stage == "full" else session.reauthenticated_at,
    )
    if stage == "full" and not was_full:
        devices.remember(ctx, ctx.user.id)


def check_code(ctx: Context, user: User, code: str) -> str:
    """Check an authenticator or recovery code, with its own guessing limit."""
    counted = f"code:{user.id}"
    guessing_limits.check(ctx.db, counted, ctx.ip)
    kind = mfa.verify(ctx.db, user.id, code)
    if kind is None:
        ctx.record(Event("mfa.failed", "failed", "user", user.id))
        raise failed(ctx, counted, user, "invalid_code", "code")
    guessing_limits.clear(ctx.db, counted)
    if kind == "recovery_code":
        ctx.record(Event("mfa.recovery_code_used", target_type="user", target_id=user.id))
    return kind


def verify_mfa(ctx: Context, code: str) -> None:
    if ctx.signed_in.stage != "mfa_required":
        raise AppError(409, "status_conflict")
    check_code(ctx, ctx.db.get_one(User, ctx.user.id), code)
    advance(ctx, mfa_verified=True)
