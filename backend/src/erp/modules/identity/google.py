"""Google journeys: sign in, link, confirm identity and accept an invitation (FR-018 to FR-020).

Google returns to one shared address. The result is then handed to the organization's own address
with a code that works once, for 60 seconds, and only in the browser that started the journey.
"""

import secrets
from datetime import timedelta
from urllib.parse import quote
from uuid import UUID, uuid7

from sqlalchemy import select
from sqlalchemy.orm import Session

from erp.adapters import google
from erp.core import clock
from erp.core.errors import AppError, conflict, not_found
from erp.core.request_context import Context
from erp.core.settings import get_settings
from erp.core.tenancy import set_organization
from erp.modules.audit.public import Event
from erp.modules.identity import invitations, passwords, sessions, sign_in, user_tokens
from erp.modules.identity.account import own_event
from erp.modules.identity.mfa import cipher
from erp.modules.identity.models import GoogleFlow, GoogleLink, User
from erp.modules.identity.tokens import hash_token, new_token
from erp.modules.organizations import public as organizations

COOKIE = "google_flow"
JOURNEY = timedelta(minutes=10)
HANDOFF = timedelta(seconds=60)


def link_of(db: Session, user_id: UUID) -> GoogleLink | None:
    return db.scalars(select(GoogleLink).where(GoogleLink.user_id == user_id)).one_or_none()


def _refused(reason: str, user_id: UUID | None = None) -> AppError:
    return AppError(
        401,
        "google_failed",
        event=Event(
            "session.sign_in", "failed", "user", user_id, new={"method": "google", "reason": reason}
        ),
    )


def start(ctx: Context, purpose: str, invitation: str | None) -> str:
    if not google.configured() or not ctx.organization.google_enabled:
        raise AppError(409, "google_unavailable")
    user_id = session_id = invitation_hash = None
    if purpose in ("link", "reauthenticate"):
        ctx.require_complete()
        if purpose == "link":
            ctx.require_confirmation()
        elif link_of(ctx.db, ctx.user.id) is None:
            raise conflict("google_unavailable")
        user_id, session_id = ctx.user.id, ctx.signed_in.id
    elif purpose == "accept_invitation":
        invitation_hash = hash_token(invitation or "")
        user_tokens.find(ctx.db, invitation_hash, "invitation")

    state = f"{ctx.organization.id.hex}.{new_token()}"
    browser, nonce, verifier = new_token(), new_token(), secrets.token_urlsafe(48)
    ctx.db.add(
        GoogleFlow(
            id=uuid7(),
            organization_id=ctx.organization.id,
            user_id=user_id,
            session_id=session_id,
            invitation_hash=invitation_hash,
            purpose=purpose,
            state_hash=hash_token(state),
            browser_hash=hash_token(browser),
            encrypted_verifier=cipher().encrypt(verifier.encode()),
            nonce=nonce,
            expires_at=clock.now() + JOURNEY,
        )
    )
    ctx.db.flush()
    ctx.cookies[COOKIE] = (browser, int(JOURNEY.total_seconds()))
    return google.authorization_url(state, nonce, verifier)


def returned(ctx: Context, state: str | None, code: str | None, error: str | None) -> str:
    """Handle Google's return on the shared address. Returns where to send the browser."""
    try:
        organization_id = UUID(hex=(state or "").split(".")[0])
    except ValueError:
        raise AppError(400, "google_failed") from None
    # The organization part of `state` only says where to look. The random part must match there.
    set_organization(ctx.db, organization_id)
    flow = ctx.db.scalars(
        select(GoogleFlow).where(GoogleFlow.state_hash == hash_token(state or "")).with_for_update()
    ).one_or_none()
    if flow is None or flow.returned_at or clock.now() >= flow.expires_at:
        raise AppError(400, "google_failed")
    flow.returned_at = clock.now()
    base = get_settings().organization_url(organizations.current(ctx.db).slug)
    if error or not code:
        return f"{base}/google#error=cancelled"
    try:
        claims = google.exchange(
            code, cipher().decrypt(flow.encrypted_verifier).decode(), flow.nonce
        )
    except google.GoogleError:
        return f"{base}/google#error=failed"
    handoff = new_token()
    flow.handoff_hash = hash_token(handoff)
    flow.verified_claims = {
        "sub": claims.sub,
        "email": claims.email,
        "email_verified": claims.email_verified,
        "hd": claims.hosted_domain,
    }
    flow.expires_at = clock.now() + HANDOFF
    ctx.db.flush()
    return f"{base}/google#code={quote(handoff)}"


def complete(ctx: Context, handoff: str) -> None:
    flow = ctx.db.scalars(
        select(GoogleFlow).where(GoogleFlow.handoff_hash == hash_token(handoff)).with_for_update()
    ).one_or_none()
    browser = ctx.request.cookies.get(COOKIE, "")
    if (
        flow is None
        or flow.used_at
        or clock.now() >= flow.expires_at
        or flow.verified_claims is None
        or not secrets.compare_digest(flow.browser_hash, hash_token(browser))
    ):
        raise AppError(400, "google_failed")
    flow.used_at = clock.now()
    ctx.cookies[COOKIE] = ("", 0)
    if not ctx.organization.google_enabled:
        raise AppError(409, "google_unavailable")
    claims = flow.verified_claims
    if not claims["email_verified"]:
        raise _refused("email not verified")
    domains = [d.lower() for d in ctx.organization.google_domains]
    # `hd` is set by Google for managed accounts. The text of an email address proves nothing.
    if domains and str(claims["hd"] or "").lower() not in domains:
        raise _refused("domain not approved")

    sub, email = str(claims["sub"]), str(claims["email"])
    if flow.purpose == "accept_invitation" and flow.invitation_hash:
        user = invitations.activate(ctx, flow.invitation_hash, "google")
        _link(ctx, user.id, sub, email)
        sign_in.begin(ctx, user, "google")
        return
    if flow.purpose == "sign_in":
        link = ctx.db.scalars(select(GoogleLink).where(GoogleLink.google_sub == sub)).one_or_none()
        # An unlinked account gets nothing, even when its email address matches a user's.
        if link is None:
            raise _refused("not linked")
        user = ctx.db.get_one(User, link.user_id)
        if user.status != "active":
            raise _refused("inactive", user.id)
        sign_in.begin(ctx, user, "google")
        return

    ctx.require_complete()
    if flow.user_id != ctx.user.id or flow.session_id != ctx.signed_in.id:
        raise AppError(400, "google_failed")
    if flow.purpose == "link":
        ctx.require_confirmation()
        if link_of(ctx.db, ctx.user.id):
            raise conflict("status_conflict")
        _link(ctx, ctx.user.id, sub, email)
    else:
        link = link_of(ctx.db, ctx.user.id)
        if link is None or link.google_sub != sub:
            raise _refused("different account", ctx.user.id)
        sessions.confirm_identity(ctx.db, ctx.signed_in.id)


def _link(ctx: Context, user_id: UUID, sub: str, email: str) -> None:
    ctx.db.add(
        GoogleLink(
            organization_id=ctx.organization.id,
            user_id=user_id,
            google_sub=sub,
            email_at_link=email,
        )
    )
    ctx.db.flush()
    ctx.record(Event("google.linked", "success", "user", user_id, new={"email": email}))


def unlink(ctx: Context) -> None:
    ctx.require_confirmation()
    link = link_of(ctx.db, ctx.user.id)
    if link is None:
        raise not_found()
    if passwords.get(ctx.db, ctx.user.id) is None:
        raise conflict("current_method_required")
    event = own_event(ctx, "google.unlinked", email=link.email_at_link)
    ctx.db.delete(link)
    ctx.record(event)
