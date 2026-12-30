"""Who may do what, and where. Pure rules, with no database access."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from uuid import UUID

from erp.modules.organizations.public import Hierarchy


@dataclass(frozen=True)
class Scope:
    type: str
    school_id: UUID | None = None
    campus_id: UUID | None = None

    def covers(self, other: Scope) -> bool:
        if self.type == "organization":
            return True
        if self.type == "school":
            return other.type != "organization" and other.school_id == self.school_id
        return other.type == "campus" and other.campus_id == self.campus_id


ORGANIZATION = Scope("organization")


def school(school_id: UUID) -> Scope:
    return Scope("school", school_id)


def campus(school_id: UUID, campus_id: UUID) -> Scope:
    return Scope("campus", school_id, campus_id)


@dataclass(frozen=True)
class RoleInfo:
    id: UUID
    name: str
    standard_key: str | None
    active: bool
    permissions: frozenset[str]


@dataclass(frozen=True)
class Assigned:
    id: UUID
    user_id: UUID
    role: RoleInfo
    scope: Scope


def scope_is_active(scope: Scope, hierarchy: Hierarchy) -> bool:
    if scope.type == "organization":
        return True
    if scope.type == "school":
        return scope.school_id in hierarchy.active_schools
    return scope.campus_id in hierarchy.active_campuses


@dataclass(frozen=True)
class Grants:
    """A user's effective permissions."""

    items: frozenset[tuple[str, Scope]] = frozenset()
    administrative: bool = False
    hierarchy: Hierarchy = field(
        default_factory=lambda: Hierarchy({}, {}, frozenset(), frozenset())
    )

    def has(self, code: str) -> bool:
        return any(c == code for c, _ in self.items)

    def allows(self, code: str, scope: Scope) -> bool:
        return any(c == code and s.covers(scope) for c, s in self.items)

    def holds_in_school(self, code: str, school_id: UUID) -> bool:
        """Held for the school or any part of it. For viewing what all its campuses share."""
        return any(
            c == code and (s == ORGANIZATION or s.school_id == school_id) for c, s in self.items
        )

    def scopes(self, code: str) -> list[Scope]:
        return [s for c, s in self.items if c == code]


def effective(
    assigned: Iterable[Assigned], hierarchy: Hierarchy, administrative_codes: frozenset[str]
) -> Grants:
    """Union of permissions from active roles at active places."""
    items = frozenset(
        (code, a.scope)
        for a in assigned
        if a.role.active and scope_is_active(a.scope, hierarchy)
        for code in a.role.permissions
    )
    return Grants(items, any(c in administrative_codes for c, _ in items), hierarchy)


def may_grant(actor: Grants, role: RoleInfo, scope: Scope) -> bool:
    """An actor can give or remove only what they hold themselves, within their own scope."""
    return actor.allows("role.assign", scope) and all(
        actor.allows(code, scope) for code in role.permissions
    )


def has_authority_over(actor: Grants, code: str, target: Iterable[Assigned]) -> bool:
    """Whole-account actions affect every place the target works, so all must be covered.

    Inactive roles and places count too: they would apply again if reactivated.
    """
    assigned = list(target)
    if not assigned:
        return actor.allows(code, ORGANIZATION)
    return all(
        actor.allows(code, a.scope)
        and all(actor.allows(permission, a.scope) for permission in a.role.permissions)
        for a in assigned
    )
