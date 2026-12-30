from typing import Annotated, Literal
from uuid import UUID

from fastapi import status
from pydantic import Field, StringConstraints
from sqlalchemy import select

from erp.core.request_context import Context, Ctx, allow, secure_router
from erp.core.schemas import AssignmentCreate, AssignmentOut, Input, Name, Output
from erp.modules.access import public as access
from erp.modules.access import service
from erp.modules.access.models import Role

router = secure_router("Roles")
ActiveStatus = Literal["active", "inactive"]


class PermissionOut(Output):
    code: str
    description: str
    is_admin: bool


class RoleOut(Output):
    id: UUID
    name: str
    description: str
    standard: bool
    status: ActiveStatus
    permissions: list[str]


class RoleWrite(Input):
    name: Name
    description: Annotated[str, StringConstraints(max_length=500)] = ""
    permissions: Annotated[list[str], Field(max_length=200)]
    status: ActiveStatus = "active"


def describe(ctx: Context, rows: list[Role]) -> list[RoleOut]:
    known = access.roles(ctx.db, [r.id for r in rows])
    return [
        RoleOut.model_validate(
            {
                "id": r.id,
                "name": r.name,
                "description": r.description,
                "standard": r.standard_key is not None,
                "status": r.status,
                "permissions": sorted(known[r.id].permissions),
            }
        )
        for r in rows
    ]


@router.get("/permissions", operation_id="listPermissions", openapi_extra=allow("role.view"))
def list_permissions(ctx: Ctx) -> list[PermissionOut]:
    return [PermissionOut.model_validate(p) for p in service.available_permissions(ctx)]


@router.get("/roles", operation_id="listRoles", openapi_extra=allow("role.view"))
def list_roles(ctx: Ctx) -> list[RoleOut]:
    order = (Role.standard_key.is_(None), Role.created_at, Role.id)
    return describe(ctx, list(ctx.db.scalars(select(Role).order_by(*order))))


@router.post(
    "/roles",
    operation_id="createRole",
    openapi_extra=allow("role.manage"),
    status_code=status.HTTP_201_CREATED,
)
def create_role(ctx: Ctx, body: RoleWrite) -> RoleOut:
    role = service.create_role(ctx, body.name, body.description, body.permissions, body.status)
    return describe(ctx, [role])[0]


@router.put("/roles/{role_id}", operation_id="updateRole", openapi_extra=allow("role.manage"))
def update_role(ctx: Ctx, role_id: UUID, body: RoleWrite) -> RoleOut:
    role = service.update_role(
        ctx, role_id, body.name, body.description, body.permissions, body.status
    )
    return describe(ctx, [role])[0]


@router.post(
    "/users/{user_id}/assignments",
    operation_id="assignRole",
    openapi_extra=allow("role.assign"),
    status_code=status.HTTP_201_CREATED,
)
def assign_role(ctx: Ctx, user_id: UUID, body: AssignmentCreate) -> AssignmentOut:
    return AssignmentOut.model_validate(access.describe(service.assign(ctx, user_id, body)))


@router.delete(
    "/users/{user_id}/assignments/{assignment_id}",
    operation_id="removeAssignment",
    openapi_extra=allow("role.assign"),
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_assignment(ctx: Ctx, user_id: UUID, assignment_id: UUID) -> None:
    service.remove(ctx, user_id, assignment_id)
