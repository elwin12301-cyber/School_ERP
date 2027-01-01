from typing import Any

import pyotp
from fastapi import status

from erp.adapters import google as google_adapter
from erp.core.errors import AppError
from erp.core.request_context import Ctx, allow, secure_router
from erp.core.settings import get_settings
from erp.modules.access import public as access
from erp.modules.identity import google, invitations, mfa, passwords, sessions, sign_in
from erp.modules.identity import schemas as s
from erp.modules.identity.account import own_event

router = secure_router("Login")


@router.get("/auth/context", operation_id="getSignInContext", openapi_extra=allow("public"))
def get_sign_in_context(ctx: Ctx) -> s.SignInContext:
    organization = ctx.organization
    demo = get_settings().demo_login(organization.slug)
    return s.SignInContext(
        name=organization.name,
        logo_url="/api/v1/organization/logo" if organization.logo_file_key else None,
        default_language=organization.default_language,
        google_enabled=organization.google_enabled and google_adapter.configured(),
        demo=s.DemoLogin(username=demo[0], password=demo[1]) if demo else None,
    )


@router.post("/auth/sign-in", operation_id="signIn", openapi_extra=allow("public"))
def sign_in_with_password(ctx: Ctx, body: s.SignIn) -> s.SignInResult:
    sign_in.with_password(ctx, body.identifier, body.password)
    return s.sign_in_result(ctx)


@router.post("/auth/mfa/verify", operation_id="verifyMfa", openapi_extra=allow("partial"))
def verify_mfa(ctx: Ctx, body: s.MfaCode) -> s.SignInResult:
    sign_in.verify_mfa(ctx, body.code)
    return s.sign_in_result(ctx)


@router.post(
    "/auth/sign-out",
    operation_id="signOut",
    openapi_extra=allow("partial"),
    status_code=status.HTTP_204_NO_CONTENT,
)
def sign_out(ctx: Ctx) -> None:
    sessions.end(ctx.db, "signed_out", session_id=ctx.signed_in.id)
    ctx.record(own_event(ctx, "session.sign_out"))
    ctx.end_cookie = True


@router.post(
    "/auth/invitations/accept", operation_id="acceptInvitation", openapi_extra=allow("public")
)
def accept_invitation(ctx: Ctx, body: s.TokenPassword) -> s.SignInResult:
    invitations.accept_with_password(ctx, body.token, body.new_password)
    return s.sign_in_result(ctx)


@router.post("/me/mfa/enrol", operation_id="startMfa", openapi_extra=allow("partial"))
def start_mfa(ctx: Ctx) -> s.MfaEnrolment:
    _may_enrol(ctx)
    secret = mfa.start(ctx.db, ctx.user.id)
    uri = pyotp.TOTP(secret).provisioning_uri(
        name=ctx.user.username, issuer_name=ctx.organization.name
    )
    return s.MfaEnrolment(secret=secret, otpauth_uri=uri)


@router.post("/me/mfa/confirm", operation_id="confirmMfa", openapi_extra=allow("partial"))
def confirm_mfa(ctx: Ctx, body: s.MfaCode) -> s.RecoveryCodes:
    _may_enrol(ctx)
    if not mfa.confirm(ctx.db, ctx.user.id, body.code):
        raise AppError(422, "invalid_code")
    codes = mfa.new_recovery_codes(ctx.db, ctx.user.id)
    ctx.record(own_event(ctx, "mfa.enabled"))
    sign_in.advance(ctx)
    return s.RecoveryCodes(codes=codes)


def _may_enrol(ctx: Ctx) -> None:
    """Someone who knows only the password must not be able to replace a user's authenticator."""
    if ctx.signed_in.stage == "mfa_required":
        raise AppError(403, "sign_in_incomplete")
    if ctx.user.mfa_enabled or ctx.signed_in.stage == "full":
        ctx.require_confirmation()


@router.get("/me", operation_id="getMe", openapi_extra=allow("session"))
def get_me(ctx: Ctx) -> s.Me:
    return describe_me(ctx)


def describe_me(ctx: Ctx) -> s.Me:
    user = ctx.user
    grants: list[dict[str, Any]] = [
        {
            "code": code,
            "scope_type": scope.type,
            "school_id": scope.school_id,
            "campus_id": scope.campus_id,
        }
        for code, scope in sorted(ctx.grants.items, key=str)
    ]
    assigned = access.assignments(ctx.db, [user.id])[user.id]
    return s.Me.model_validate(
        {
            "id": user.id,
            "kind": user.kind,
            "full_name": user.full_name,
            "username": user.username,
            "email": user.email,
            "email_verified": user.email_verified,
            "language": user.language,
            "has_password": passwords.get(ctx.db, user.id) is not None,
            "google_linked": google.link_of(ctx.db, user.id) is not None,
            "mfa_enabled": user.mfa_enabled,
            "mfa_required": ctx.grants.administrative,
            "assignments": [access.describe(a) for a in assigned],
            "permissions": grants,
        }
    )
