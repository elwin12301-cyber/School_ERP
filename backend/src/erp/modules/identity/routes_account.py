from uuid import UUID

from fastapi import status

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.identity import account, password_reset, users
from erp.modules.identity import schemas as s
from erp.modules.identity.routes_login import describe_me

router = secure_router("My account")


@router.post(
    "/auth/password/forgot",
    operation_id="requestPasswordReset",
    openapi_extra=allow("public"),
    status_code=status.HTTP_202_ACCEPTED,
)
def request_password_reset(ctx: Ctx, body: s.ResetRequest) -> None:
    password_reset.request(ctx, body.identifier)


@router.post(
    "/auth/password/reset",
    operation_id="resetPassword",
    openapi_extra=allow("public"),
    status_code=status.HTTP_204_NO_CONTENT,
)
def reset_password(ctx: Ctx, body: s.TokenPassword) -> None:
    password_reset.complete(ctx, body.token, body.new_password)


@router.post(
    "/auth/email/verify",
    operation_id="verifyEmail",
    openapi_extra=allow("public"),
    status_code=status.HTTP_204_NO_CONTENT,
)
def verify_email(ctx: Ctx, body: s.TokenInput) -> None:
    account.verify_email(ctx, body.token)


@router.patch("/me", operation_id="updateMe", openapi_extra=allow("session"))
def update_me(ctx: Ctx, body: s.MeUpdate) -> s.Me:
    account.update(ctx, body.model_dump(exclude_unset=True))
    return describe_me(ctx)


@router.post(
    "/me/reauthenticate",
    operation_id="reauthenticate",
    openapi_extra=allow("session"),
    status_code=status.HTTP_204_NO_CONTENT,
)
def reauthenticate(ctx: Ctx, body: s.Reauthenticate) -> None:
    account.reauthenticate(ctx, body.password, body.code)


@router.put("/me/password", operation_id="changePassword", openapi_extra=allow("partial"))
def change_password(ctx: Ctx, body: s.NewPassword) -> s.SignInResult:
    account.change_password(ctx, body.new_password)
    return s.sign_in_result(ctx)


@router.post(
    "/users/{user_id}/reset-access",
    operation_id="resetUserAccess",
    openapi_extra=allow("user.reset_access"),
    tags=["Users"],
)
def reset_user_access(ctx: Ctx, user_id: UUID) -> s.AccessReset:
    temporary = password_reset.by_administrator(ctx, users.get(ctx, user_id))
    return s.AccessReset(
        method="temporary_password" if temporary else "email", temporary_password=temporary
    )
