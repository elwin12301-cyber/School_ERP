"""Custom roles and role assignments (FR-028 to FR-030)."""

from uuid import UUID, uuid7

from sqlalchemy import delete, insert, select

from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.core.schemas import AssignmentCreate
from erp.modules.access import public as access
from erp.modules.access.models import Permission, Role, RoleAssignment, RolePermission
from erp.modules.audit.public import Event, changes
from erp.modules.identity import public as identity


def available_permissions(ctx: Context) -> list[Permission]:
    level = "platform" if ctx.organization.is_platform else "organization"
    return list(
        ctx.db.scalars(
            select(Permission).where(Permission.highest_scope == level).order_by(Permission.code)
        )
    )


def _check(ctx: Context, permissions: list[str]) -> None:
    access.require(ctx.grants, "role.manage", access.ORGANIZATION)
    known = {p.code for p in available_permissions(ctx)}
    if not known.issuperset(permissions):
        raise invalid("permissions", "unknown")
    for code in permissions:
        access.require(ctx.grants, code, access.ORGANIZATION)


def _save_permissions(ctx: Context, role: Role, permissions: list[str]) -> None:
    ctx.db.execute(delete(RolePermission).where(RolePermission.role_id == role.id))
    if permissions:
        ctx.db.execute(
            insert(RolePermission),
            [
                {
                    "organization_id": role.organization_id,
                    "role_id": role.id,
                    "permission_code": code,
                }
                for code in sorted(set(permissions))
            ],
        )


def _values(role: Role, permissions: list[str]) -> dict[str, object]:
    return {
        "name": role.name,
        "description": role.description,
        "status": role.status,
        "permissions": sorted(set(permissions)),
    }


def create_role(
    ctx: Context, name: str, description: str, permissions: list[str], status: str
) -> Role:
    _check(ctx, permissions)
    role = Role(
        id=uuid7(),
        organization_id=ctx.organization.id,
        name=name,
        description=description,
        status=status,
    )
    ctx.db.add(role)
    ctx.db.flush()
    _save_permissions(ctx, role, permissions)
    new = _values(role, permissions)
    ctx.record(Event("role.created", "success", "role", role.id, new=new))
    return role


def update_role(
    ctx: Context, role_id: UUID, name: str, description: str, permissions: list[str], status: str
) -> Role:
    role = ctx.db.scalars(select(Role).where(Role.id == role_id).with_for_update()).one_or_none()
    if role is None:
        raise not_found()
    if role.standard_key:
        raise conflict("standard_role")
    current = sorted(access.roles(ctx.db, [role_id])[role_id].permissions)
    # Removing a permission also needs it, or a lesser administrator could disarm others.
    _check(ctx, [*permissions, *current])
    # Users can never change their own access, and editing a role they hold would do that.
    holds = select(RoleAssignment.id).where(
        RoleAssignment.role_id == role_id, RoleAssignment.user_id == ctx.user.id
    )
    if ctx.db.scalars(holds).first():
        raise access.denied("role.manage", role=role.name)
    before = _values(role, current)
    role.name, role.description, role.status = name, description, status
    ctx.db.flush()
    _save_permissions(ctx, role, permissions)
    old, new = changes(before, _values(role, permissions))
    if new:
        ctx.record(Event("role.updated", "success", "role", role.id, old=old, new=new))
    return role


def _target(ctx: Context, user_id: UUID) -> str:
    """The user must exist, be visible to the actor and not be the actor. Returns their name."""
    visible = access.visible_user_ids(ctx.db, ctx.grants, "user.view")
    found = identity.get_users(ctx.db, [user_id])
    if not found or found[user_id].kind != "staff":
        raise not_found()
    if visible is not None and user_id not in visible:
        raise access.hidden_user(user_id)
    if user_id == ctx.user.id:
        raise access.denied("role.assign", reason="own access")
    return found[user_id].full_name


def assign(ctx: Context, user_id: UUID, body: AssignmentCreate) -> access.Assigned:
    person = _target(ctx, user_id)
    scope = access.resolve_scope(ctx.grants, body.scope_type, body.school_id, body.campus_id)
    role = access.roles(ctx.db, [body.role_id]).get(body.role_id)
    if role is None or not role.active:
        raise invalid("role_id", "unknown")
    access.require_grantable(ctx.grants, role, scope)
    assigned = access.assign(ctx.db, user_id, role, scope, ctx.user.id)
    ctx.record(access.assignment_event("assignment.created", assigned, person))
    return assigned


def remove(ctx: Context, user_id: UUID, assignment_id: UUID) -> None:
    person = _target(ctx, user_id)
    found = [a for a in access.assignments(ctx.db, [user_id])[user_id] if a.id == assignment_id]
    if not found:
        raise not_found()
    assigned = found[0]
    access.require_grantable(ctx.grants, assigned.role, assigned.scope)
    if (
        assigned.role.standard_key
        in (access.ORGANIZATION_ADMINISTRATOR, access.PLATFORM_ADMINISTRATOR)
        and assigned.scope == access.ORGANIZATION
    ):
        access.ensure_administrator_remains(ctx.db, without=user_id)
    ctx.db.execute(delete(RoleAssignment).where(RoleAssignment.id == assignment_id))
    ctx.record(access.assignment_event("assignment.removed", assigned, person))
