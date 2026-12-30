from uuid import UUID

from fastapi import status
from sqlalchemy import select

from erp.core import paging
from erp.core.errors import conflict, not_found
from erp.core.request_context import Ctx, allow, secure_router
from erp.core.schemas import ReasonInput
from erp.modules.access import public as access
from erp.modules.audit.public import Event
from erp.modules.identity import mfa, sessions, users
from erp.modules.identity import public as identity
from erp.modules.identity import schemas as s
from erp.modules.identity.account import own_event
from erp.modules.identity.models import Session, SignInAttempt

router = secure_router("My account")


@router.post(
    "/me/mfa/recovery-codes",
    operation_id="replaceRecoveryCodes",
    openapi_extra=allow("session"),
)
def replace_recovery_codes(ctx: Ctx) -> s.RecoveryCodes:
    ctx.require_confirmation()
    if not ctx.user.mfa_enabled:
        raise conflict("status_conflict")
    ctx.record(own_event(ctx, "mfa.recovery_codes_replaced"))
    return s.RecoveryCodes(codes=mfa.new_recovery_codes(ctx.db, ctx.user.id))


@router.delete(
    "/me/mfa",
    operation_id="disableMfa",
    openapi_extra=allow("session"),
    status_code=status.HTTP_204_NO_CONTENT,
)
def disable_mfa(ctx: Ctx) -> None:
    ctx.require_confirmation()
    if ctx.grants.administrative:
        raise conflict("mfa_mandatory")
    if not ctx.user.mfa_enabled:
        raise conflict("status_conflict")
    mfa.remove(ctx.db, ctx.user.id)
    ctx.record(own_event(ctx, "mfa.disabled"))


@router.get("/me/sessions", operation_id="listSessions", openapi_extra=allow("session"))
def list_sessions(ctx: Ctx) -> list[s.SessionOut]:
    rows = sessions.active(ctx.db, ctx.user.id, ctx.organization)
    return [
        s.SessionOut(
            id=r.id,
            device_label=r.device_label,
            ip_address=r.ip_address,
            created_at=r.created_at,
            last_seen_at=r.last_seen_at,
            current=r.id == ctx.signed_in.id,
        )
        for r in rows
    ]


@router.delete(
    "/me/sessions",
    operation_id="endAllSessions",
    openapi_extra=allow("session"),
    status_code=status.HTTP_204_NO_CONTENT,
)
def end_all_sessions(ctx: Ctx) -> None:
    sessions.end(ctx.db, "signed_out_everywhere", user_id=ctx.user.id)
    ctx.record(own_event(ctx, "session.ended_all"))
    ctx.end_cookie = True


@router.delete(
    "/me/sessions/{session_id}",
    operation_id="endSession",
    openapi_extra=allow("session"),
    status_code=status.HTTP_204_NO_CONTENT,
)
def end_session(ctx: Ctx, session_id: UUID) -> None:
    own = select(Session.id).where(Session.id == session_id, Session.user_id == ctx.user.id)
    if ctx.db.scalars(own).first() is None:
        raise not_found()
    sessions.end(ctx.db, "ended_by_user", session_id=session_id)
    ctx.record(own_event(ctx, "session.ended", session_id=session_id))
    ctx.end_cookie = session_id == ctx.signed_in.id


@router.get("/me/sign-ins", operation_id="listSignIns", openapi_extra=allow("session"))
def list_sign_ins(ctx: Ctx, cursor: paging.Cursor = None, limit: paging.Limit = 50) -> s.SignInPage:
    rows, following = paging.page(
        ctx.db,
        select(SignInAttempt).where(SignInAttempt.user_id == ctx.user.id),
        SignInAttempt.id,
        cursor,
        limit,
    )
    return s.SignInPage(
        items=[
            s.SignInRecord(
                occurred_at=r.created_at,
                succeeded=r.succeeded,
                ip_address=r.ip_address,
                device_label=r.device_label,
            )
            for r in rows
        ],
        next_cursor=following,
    )


@router.post(
    "/users/{user_id}/reset-mfa",
    operation_id="resetUserMfa",
    openapi_extra=allow("user.reset_access"),
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Users"],
)
def reset_user_mfa(ctx: Ctx, user_id: UUID, body: ReasonInput) -> None:
    user = users.get(ctx, user_id)
    access.require_authority(ctx.db, ctx.grants, "user.reset_access", ctx.user.id, user.id)
    identity.remove_mfa(ctx.db, user.id)
    school = access.home_school(ctx.db, user.id)
    ctx.record(
        Event(
            "mfa.admin_reset",
            "success",
            "user",
            user.id,
            school,
            new={"reason": body.reason},
            person=user.full_name,
        )
    )
