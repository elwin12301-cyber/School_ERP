"""What other modules may use from access."""

from collections.abc import Collection
from dataclasses import replace
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import and_, delete, func, insert, or_, select
from sqlalchemy.orm import Session

from erp.core.errors import AppError, conflict, invalid
from erp.core.tenancy import current_organization
from erp.modules.access.catalogue import (
    ORGANIZATION_ADMINISTRATOR,
    PLATFORM_ADMINISTRATOR,
    STANDARD_ROLES,
)
from erp.modules.access.models import Permission, Role, RoleAssignment, RolePermission
from erp.modules.access.policy import (
    ORGANIZATION,
    Assigned,
    Grants,
    RoleInfo,
    Scope,
    campus,
    effective,
    has_authority_over,
    may_grant,
    school,
)
from erp.modules.audit.public import Event
from erp.modules.identity import public as identity
from erp.modules.organizations import public as organizations

__all__ = [
    "ORGANIZATION",
    "ORGANIZATION_ADMINISTRATOR",
    "PLATFORM_ADMINISTRATOR",
    "Assigned",
    "Grants",
    "RoleInfo",
    "Scope",
    "administrators",
    "assign",
    "assignment_event",
    "assignments",
    "campus",
    "create_standard_roles",
    "denied",
    "describe",
    "ensure_administrator_remains",
    "home_school",
    "load_grants",
    "remove_all",
    "require",
    "require_authority",
    "require_grantable",
    "resolve_scope",
    "role_by_key",
    "roles",
    "school",
    "user_ids_at_school",
    "user_ids_covering_campus",
    "visible_user_ids",
]


# One statement per question. These run on every request, so each extra round trip costs capacity.
_CODES = (
    select(func.array_agg(RolePermission.permission_code))
    .where(RolePermission.role_id == Role.id)
    .scalar_subquery()
)
_ROLE = (Role.id, Role.name, Role.standard_key, Role.status, _CODES)


def _role(
    id_: UUID, name: str, standard_key: str | None, status: str, codes: list[str] | None
) -> RoleInfo:
    return RoleInfo(id_, name, standard_key, status == "active", frozenset(codes or ()))


def roles(db: Session, ids: Collection[UUID] | None = None) -> dict[UUID, RoleInfo]:
    query = select(*_ROLE)
    if ids is not None:
        query = query.where(Role.id.in_(ids))
    return {row[0]: _role(*row) for row in db.execute(query)}


def assignments(db: Session, user_ids: Collection[UUID]) -> dict[UUID, list[Assigned]]:
    given = RoleAssignment
    rows = db.execute(
        select(given.id, given.user_id, given.scope_type, given.school_id, given.campus_id, *_ROLE)
        .join(Role, Role.id == given.role_id)
        .where(given.user_id.in_(user_ids))
        .order_by(given.created_at, given.id)
    )
    result: dict[UUID, list[Assigned]] = {u: [] for u in user_ids}
    for row in rows:
        id_, user_id, scope_type, school_id, campus_id = row[:5]
        role: Any = row[5:]
        scope = Scope(scope_type, school_id, campus_id)
        result[user_id].append(Assigned(id_, user_id, _role(*role), scope))
    return result


_administrative: frozenset[str] = frozenset()


def administrative_permissions(db: Session) -> frozenset[str]:
    """Kept in memory: the permission list changes only with a release, never while running."""
    global _administrative
    if not _administrative:
        _administrative = frozenset(db.scalars(select(Permission.code).where(Permission.is_admin)))
    return _administrative


def members(db: Session, school_id: UUID, campus_ids: Collection[UUID] | None) -> set[UUID]:
    """Users with a role at a school, or only at some of its campuses. For notices to staff."""
    row = RoleAssignment
    query = select(row.user_id).where(row.school_id == school_id)
    if campus_ids is not None:
        query = query.where(row.campus_id.in_(campus_ids))
    return set(db.scalars(query))


def load_grants(db: Session, user_id: UUID) -> Grants:
    """Effective permissions of an active user, read fresh so that removals apply at once."""
    given = assignments(db, [user_id])[user_id]
    return effective(given, organizations.hierarchy(db), administrative_permissions(db))


def denied(code: str, scope: Scope = ORGANIZATION, **extra: str) -> AppError:
    return AppError(
        403,
        "forbidden",
        event=Event(
            "access.denied",
            "denied",
            school_id=scope.school_id,
            campus_id=scope.campus_id,
            new={"permission": code, "scope_type": scope.type, **extra},
        ),
    )


def hidden_user(user_id: UUID) -> AppError:
    """The actor sees "not found", while the history shows whom they tried to reach."""
    error = denied("user.view", reason="not visible")
    if error.event:
        error.event = replace(error.event, target_type="user", target_id=user_id)
    return AppError(404, "not_found", event=error.event)


def require(grants: Grants, code: str, scope: Scope) -> None:
    if not grants.allows(code, scope):
        raise denied(code, scope)


def require_grantable(grants: Grants, role: RoleInfo, scope: Scope) -> None:
    if not may_grant(grants, role, scope):
        error = denied("role.assign", scope, role=role.name)
        missing = sorted(p for p in role.permissions if not grants.allows(p, scope))
        if missing and grants.allows("role.assign", scope):
            error.fields = {"missing_permissions": ", ".join(missing)}
        raise error


def require_authority(
    db: Session, grants: Grants, code: str, actor_id: UUID, target_id: UUID
) -> None:
    if actor_id == target_id:
        raise AppError(403, "not_on_yourself")
    if not has_authority_over(grants, code, assignments(db, [target_id])[target_id]):
        raise denied(code, reason="target has wider access")


def administrators(db: Session, key: str = ORGANIZATION_ADMINISTRATOR) -> list[UUID]:
    """Users holding the top administrator role for the whole organization, active or not."""
    return list(
        db.scalars(
            select(RoleAssignment.user_id)
            .join(Role, Role.id == RoleAssignment.role_id)
            .where(Role.standard_key == key, RoleAssignment.scope_type == "organization")
        )
    )


def ensure_administrator_remains(db: Session, without: UUID) -> None:
    """Refuse to remove the last active administrator, even when two removals race."""
    organization = organizations.current(db, lock=True)
    key = PLATFORM_ADMINISTRATOR if organization.is_platform else ORGANIZATION_ADMINISTRATOR
    holders = administrators(db, key)
    if without in holders and not identity.active_ids(db, [h for h in holders if h != without]):
        raise conflict("last_administrator")


def create_standard_roles(db: Session) -> None:
    organization_id = current_organization(db)
    for key, (name, permissions) in STANDARD_ROLES.items():
        role = Role(
            id=uuid7(), organization_id=organization_id, name=name, standard_key=key, description=""
        )
        db.add(role)
        db.flush()
        db.execute(
            insert(RolePermission),
            [
                {"organization_id": organization_id, "role_id": role.id, "permission_code": p}
                for p in permissions
            ],
        )


def role_by_key(db: Session, key: str) -> RoleInfo:
    role_id = db.execute(select(Role.id).where(Role.standard_key == key)).scalar_one()
    return roles(db, [role_id])[role_id]


def assign(db: Session, user_id: UUID, role: RoleInfo, scope: Scope, by: UUID | None) -> Assigned:
    """Save an assignment. The caller must already have checked that it is allowed."""
    row = RoleAssignment(
        id=uuid7(),
        organization_id=current_organization(db),
        user_id=user_id,
        role_id=role.id,
        scope_type=scope.type,
        school_id=scope.school_id,
        campus_id=scope.campus_id,
        assigned_by=by,
    )
    db.add(row)
    db.flush()
    return Assigned(row.id, user_id, role, scope)


def remove_all(db: Session, user_id: UUID) -> list[Assigned]:
    """Take every role from an account that has ended."""
    found = assignments(db, [user_id])[user_id]
    db.execute(delete(RoleAssignment).where(RoleAssignment.user_id == user_id))
    return found


def visible_user_ids(db: Session, grants: Grants, code: str) -> set[UUID] | None:
    """Users with a role inside the scopes where `code` is held. None means everyone."""
    scopes = grants.scopes(code)
    if ORGANIZATION in scopes:
        return None
    schools = [s.school_id for s in scopes if s.type == "school"]
    campuses = [s.campus_id for s in scopes if s.type == "campus"]
    return set(
        db.scalars(
            select(RoleAssignment.user_id).where(
                or_(
                    RoleAssignment.school_id.in_(schools),
                    RoleAssignment.campus_id.in_(campuses),
                )
            )
        )
    )


def home_school(db: Session, user_id: UUID) -> UUID | None:
    """The one school where a user works, so that its administrator sees related audit events."""
    found = {a.scope.school_id for a in assignments(db, [user_id])[user_id]}
    return found.pop() if len(found) == 1 else None


def user_ids_at_school(db: Session, school_id: UUID) -> set[UUID]:
    return set(
        db.scalars(select(RoleAssignment.user_id).where(RoleAssignment.school_id == school_id))
    )


def user_ids_covering_campus(db: Session, school_id: UUID, campus_id: UUID) -> set[UUID]:
    """Users with an active role at the campus, its school or the organization."""
    given = RoleAssignment
    return set(
        db.scalars(
            select(given.user_id)
            .join(Role, Role.id == given.role_id)
            .where(
                Role.status == "active",
                or_(
                    given.scope_type == "organization",
                    and_(given.scope_type == "school", given.school_id == school_id),
                    given.campus_id == campus_id,
                ),
            )
        )
    )


def resolve_scope(
    grants: Grants, scope_type: str, school_id: UUID | None, campus_id: UUID | None
) -> Scope:
    """A scope named in a request. Places in other organizations do not exist here."""
    known = grants.hierarchy
    if scope_type == "organization":
        if school_id or campus_id:
            raise invalid("scope_type", "conflict")
        return ORGANIZATION
    if school_id not in known.active_schools:
        raise invalid("school_id", "unknown")
    if scope_type == "school":
        if campus_id:
            raise invalid("scope_type", "conflict")
        return Scope("school", school_id)
    if campus_id not in known.active_campuses or known.campus_schools[campus_id] != school_id:
        raise invalid("campus_id", "unknown")
    return Scope("campus", school_id, campus_id)


def describe(assigned: Assigned) -> dict[str, Any]:
    return {
        "id": assigned.id,
        "user_id": assigned.user_id,
        "role_id": assigned.role.id,
        "role_name": assigned.role.name,
        "scope_type": assigned.scope.type,
        "school_id": assigned.scope.school_id,
        "campus_id": assigned.scope.campus_id,
    }


def assignment_event(action: str, assigned: Assigned, person: str) -> Event:
    values = {**describe(assigned), "role": assigned.role.name}
    return Event(
        action,
        "success",
        "user",
        assigned.user_id,
        assigned.scope.school_id,
        assigned.scope.campus_id,
        person=person,
        **{"old" if action == "assignment.removed" else "new": values},
    )
