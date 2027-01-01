"""Managing staff accounts (FR-011, FR-025)."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import Select, func, or_, select

from erp.core import jobs, paging
from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.core.schemas import AssignmentCreate
from erp.modules.access import public as access
from erp.modules.audit.public import Event, changes
from erp.modules.identity import accounts, sessions, user_tokens
from erp.modules.identity.models import User


def _visible(ctx: Context) -> Select[User]:
    query = select(User).where(User.kind == "staff")  # guardians belong to the portal
    ids = access.visible_user_ids(ctx.db, ctx.grants, "user.view")
    return query if ids is None else query.where(User.id.in_(ids))


def get(ctx: Context, user_id: UUID) -> User:
    """A user the actor may view. Anyone else looks exactly like a user who does not exist."""
    user = ctx.db.scalars(_visible(ctx).where(User.id == user_id)).one_or_none()
    if user is None:
        if ctx.db.get(User, user_id):
            raise access.hidden_user(user_id)
        raise not_found()
    return user


def search(
    ctx: Context,
    q: str | None,
    status: str | None,
    school_id: UUID | None,
    cursor: str | None,
    limit: int,
) -> tuple[list[User], str | None]:
    query = _visible(ctx)
    if q:
        term = "%" + q.lower().replace("\\", r"\\").replace("%", r"\%").replace("_", r"\_") + "%"
        query = query.where(
            or_(
                func.lower(User.full_name).like(term),
                func.lower(User.username).like(term),
                func.lower(User.email).like(term),
            )
        )
    if status:
        query = query.where(User.status == status)
    if school_id:
        query = query.where(User.id.in_(access.user_ids_at_school(ctx.db, school_id)))
    return paging.page(ctx.db, query, User.id, cursor, limit)


def resolve(
    ctx: Context, wanted: Sequence[AssignmentCreate]
) -> list[tuple[access.RoleInfo, access.Scope]]:
    """Check every requested role before anything is created."""
    result = []
    for item in wanted:
        scope = access.resolve_scope(ctx.grants, item.scope_type, item.school_id, item.campus_id)
        role = access.roles(ctx.db, [item.role_id]).get(item.role_id)
        if role is None or not role.active:
            raise invalid("role_id", "unknown")
        access.require_grantable(ctx.grants, role, scope)
        result.append((role, scope))
    return result


def create(
    ctx: Context, full_name: str, username: str, email: str | None, wanted: list[AssignmentCreate]
) -> tuple[User, str | None]:
    grants = resolve(ctx, wanted)
    for _, scope in grants:
        access.require(ctx.grants, "user.invite", scope)
    user = accounts.create(ctx.db, full_name, username, email)
    for role, scope in grants:
        assigned = access.assign(ctx.db, user.id, role, scope, ctx.user.id)
        ctx.record(access.assignment_event("assignment.created", assigned, full_name))
    school = access.home_school(ctx.db, user.id)
    values = {"full_name": user.full_name, "username": user.username, "email": user.email}
    ctx.record(Event("user.created", "success", "user", user.id, school, new=values))
    if email:
        accounts.request_invitation(ctx.db, user.id)
        ctx.record(
            Event("invitation.requested", "success", "user", user.id, school, person=full_name)
        )
        return user, None
    return user, accounts.issue_temporary_password(ctx.db, user)


def update(ctx: Context, user_id: UUID, values: dict[str, str | None]) -> User:
    user = get(ctx, user_id)
    access.require_authority(ctx.db, ctx.grants, "user.manage", ctx.user.id, user.id)
    before = {"full_name": user.full_name, "username": user.username, "email": user.email}
    for name in ("full_name", "username"):
        if values.get(name):
            setattr(user, name, values[name])
    if "email" in values and values["email"] != user.email:
        user.email = values["email"]
        # Nobody has proved they receive this address, so it cannot be used to sign in or reset.
        user.email_verified_at = None
        for purpose in ("invitation", "password_reset", "email_verification"):
            user_tokens.revoke(ctx.db, user, purpose)
        if user.status == "invited" and user.email:
            accounts.request_invitation(ctx.db, user.id)
        elif user.status == "active" and user.email:
            jobs.enqueue(
                ctx.db,
                "send_email_verification",
                {"user_id": str(user.id), "email": user.email},
            )
    ctx.db.flush()
    after = {"full_name": user.full_name, "username": user.username, "email": user.email}
    old, new = changes(before, after)
    if new:
        school = access.home_school(ctx.db, user.id)
        ctx.record(Event("user.updated", "success", "user", user.id, school, old=old, new=new))
    return user


def deactivate(ctx: Context, user_id: UUID) -> User:
    user = get(ctx, user_id)
    access.require_authority(ctx.db, ctx.grants, "user.manage", ctx.user.id, user.id)
    if user.status != "active":
        raise conflict("status_conflict")
    access.ensure_administrator_remains(ctx.db, without=user.id)
    user.status = "inactive"
    ctx.db.flush()
    sessions.end(ctx.db, "deactivated", user_id=user.id)
    for purpose in ("password_reset", "email_verification"):
        user_tokens.revoke(ctx.db, user, purpose)
    _status_event(ctx, "user.deactivated", user, "active")
    return user


def reactivate(ctx: Context, user_id: UUID) -> User:
    user = get(ctx, user_id)
    access.require_authority(ctx.db, ctx.grants, "user.manage", ctx.user.id, user.id)
    if user.status != "inactive":
        raise conflict("status_conflict")
    # Someone whose invitation was revoked never had a way to sign in, so invite them again.
    user.status = "active" if accounts.can_sign_in(ctx.db, user.id) else "invited"
    ctx.db.flush()
    if user.status == "invited" and user.email:
        accounts.request_invitation(ctx.db, user.id)
    _status_event(ctx, "user.reactivated", user, "inactive")
    return user


def _status_event(ctx: Context, action: str, user: User, old: str) -> None:
    school = access.home_school(ctx.db, user.id)
    old_status, new_status = {"status": old}, {"status": user.status}
    ctx.record(
        Event(
            action,
            "success",
            "user",
            user.id,
            school,
            old=old_status,
            new=new_status,
            person=user.full_name,
        )
    )
