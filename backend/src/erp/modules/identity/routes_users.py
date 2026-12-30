from typing import Annotated, Literal
from uuid import UUID

from fastapi import Query, status

from erp.core import idempotency, paging
from erp.core.errors import invalid
from erp.core.request_context import Context, Ctx, allow, secure_router
from erp.modules.access import public as access
from erp.modules.identity import invitations, users
from erp.modules.identity import public as identity
from erp.modules.identity import schemas as s
from erp.modules.identity.models import User

router = secure_router("Users")


def describe(ctx: Context, rows: list[User]) -> list[s.UserOut]:
    ids = [r.id for r in rows]
    info = identity.get_users(ctx.db, ids)
    assigned = access.assignments(ctx.db, ids)
    return [
        s.UserOut.model_validate(
            {
                "id": i,
                "full_name": info[i].full_name,
                "username": info[i].username,
                "email": info[i].email,
                "status": info[i].status,
                "mfa_enabled": info[i].mfa_enabled,
                "assignments": [access.describe(a) for a in assigned[i]],
            }
        )
        for i in ids
    ]


@router.get("/users", operation_id="listUsers", openapi_extra=allow("user.view"))
def list_users(
    ctx: Ctx,
    q: Annotated[str | None, Query(max_length=200)] = None,
    status: Literal["invited", "active", "inactive"] | None = None,
    school_id: UUID | None = None,
    cursor: paging.Cursor = None,
    limit: paging.Limit = 50,
) -> s.UserPage:
    rows, following = users.search(ctx, q, status, school_id, cursor, limit)
    return s.UserPage(items=describe(ctx, rows), next_cursor=following)


@router.post(
    "/users",
    operation_id="createUser",
    openapi_extra=allow("user.invite"),
    status_code=status.HTTP_201_CREATED,
)
def create_user(
    ctx: Ctx, body: s.UserCreate, idempotency_key: idempotency.IdempotencyKey = None
) -> s.UserCreated:
    if not body.assignments:
        raise invalid("assignments", "required")
    content = body.model_dump(mode="json")
    earlier = idempotency.previous(ctx.db, "createUser", idempotency_key, content)
    if earlier:
        return s.UserCreated(
            user=describe(ctx, [users.get(ctx, earlier)])[0], temporary_password=None
        )
    user, temporary = users.create(ctx, body.full_name, body.username, body.email, body.assignments)
    idempotency.remember(ctx.db, "createUser", idempotency_key, content, user.id)
    return s.UserCreated(user=describe(ctx, [user])[0], temporary_password=temporary)


@router.get("/users/{user_id}", operation_id="getUser", openapi_extra=allow("user.view"))
def get_user(ctx: Ctx, user_id: UUID) -> s.UserOut:
    return describe(ctx, [users.get(ctx, user_id)])[0]


@router.patch("/users/{user_id}", operation_id="updateUser", openapi_extra=allow("user.manage"))
def update_user(ctx: Ctx, user_id: UUID, body: s.UserUpdate) -> s.UserOut:
    return describe(ctx, [users.update(ctx, user_id, body.model_dump(exclude_unset=True))])[0]


@router.post(
    "/users/{user_id}/invitation",
    operation_id="resendInvitation",
    openapi_extra=allow("user.invite"),
    status_code=status.HTTP_202_ACCEPTED,
)
def resend_invitation(ctx: Ctx, user_id: UUID) -> None:
    user = users.get(ctx, user_id)
    access.require_authority(ctx.db, ctx.grants, "user.invite", ctx.user.id, user.id)
    invitations.resend(ctx, user)


@router.delete(
    "/users/{user_id}/invitation",
    operation_id="revokeInvitation",
    openapi_extra=allow("user.invite"),
    status_code=status.HTTP_204_NO_CONTENT,
)
def revoke_invitation(ctx: Ctx, user_id: UUID) -> None:
    user = users.get(ctx, user_id)
    access.require_authority(ctx.db, ctx.grants, "user.invite", ctx.user.id, user.id)
    invitations.revoke(ctx, user)


@router.post(
    "/users/{user_id}/deactivate",
    operation_id="deactivateUser",
    openapi_extra=allow("user.manage"),
)
def deactivate_user(ctx: Ctx, user_id: UUID) -> s.UserOut:
    return describe(ctx, [users.deactivate(ctx, user_id)])[0]


@router.post(
    "/users/{user_id}/reactivate",
    operation_id="reactivateUser",
    openapi_extra=allow("user.manage"),
)
def reactivate_user(ctx: Ctx, user_id: UUID) -> s.UserOut:
    return describe(ctx, [users.reactivate(ctx, user_id)])[0]
