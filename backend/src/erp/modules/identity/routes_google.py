from fastapi import status
from fastapi.responses import RedirectResponse

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.identity import google
from erp.modules.identity import schemas as s

router = secure_router("Google")


@router.post("/auth/google/start", operation_id="startGoogle", openapi_extra=allow("public"))
def start_google(ctx: Ctx, body: s.GoogleStart) -> s.GoogleStarted:
    return s.GoogleStarted(authorization_url=google.start(ctx, body.purpose, body.invitation_token))


@router.get(
    "/auth/google/callback",
    operation_id="googleCallback",
    openapi_extra=allow("public"),
    status_code=status.HTTP_303_SEE_OTHER,
    response_class=RedirectResponse,
)
def google_callback(
    ctx: Ctx, state: str | None = None, code: str | None = None, error: str | None = None
) -> RedirectResponse:
    return RedirectResponse(google.returned(ctx, state, code, error), status.HTTP_303_SEE_OTHER)


@router.post("/auth/google/complete", operation_id="completeGoogle", openapi_extra=allow("public"))
def complete_google(ctx: Ctx, body: s.Handoff) -> s.SignInResult:
    google.complete(ctx, body.code)
    return s.sign_in_result(ctx)


@router.delete(
    "/me/google",
    operation_id="unlinkGoogle",
    openapi_extra=allow("session"),
    status_code=status.HTTP_204_NO_CONTENT,
)
def unlink_google(ctx: Ctx) -> None:
    google.unlink(ctx)
