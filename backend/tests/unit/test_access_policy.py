"""Permission rules, without a database (FR-026, FR-029, FR-030)."""

from uuid import uuid4

from erp.modules.access.policy import (
    ORGANIZATION,
    Assigned,
    RoleInfo,
    campus,
    effective,
    has_authority_over,
    may_grant,
    school,
)
from erp.modules.organizations.public import Hierarchy

S1, S2, C1, C2, C3 = (uuid4() for _ in range(5))
ALL = Hierarchy({}, {C1: S1, C2: S1, C3: S2}, frozenset({S1, S2}), frozenset({C1, C2, C3}))
TEACHER = RoleInfo(uuid4(), "Teacher", None, True, frozenset({"school.view"}))
MANAGER = RoleInfo(
    uuid4(), "Manager", None, True, frozenset({"school.view", "role.assign", "user.manage"})
)
OWNER = RoleInfo(
    uuid4(),
    "Owner",
    None,
    True,
    frozenset({"school.view", "role.assign", "user.manage", "role.manage"}),
)


def give(role, scope):
    return Assigned(uuid4(), uuid4(), role, scope)


def grants(*assigned, hierarchy=ALL):
    return effective(assigned, hierarchy, frozenset({"role.assign", "user.manage", "role.manage"}))


def test_nothing_is_allowed_by_default():
    assert not grants().allows("school.view", ORGANIZATION)
    assert not grants(give(TEACHER, ORGANIZATION)).allows("user.manage", school(S1))


def test_scopes_apply_downwards_only():
    at_campus = grants(give(TEACHER, campus(S1, C1)))
    assert at_campus.allows("school.view", campus(S1, C1))
    assert not at_campus.allows("school.view", campus(S1, C2))
    assert not at_campus.allows("school.view", school(S1))
    at_school = grants(give(TEACHER, school(S1)))
    assert at_school.allows("school.view", campus(S1, C2))
    assert not at_school.allows("school.view", campus(S2, C3))
    assert not at_school.allows("school.view", ORGANIZATION)
    assert grants(give(TEACHER, ORGANIZATION)).allows("school.view", campus(S2, C3))


def test_roles_add_together_but_only_within_each_scope():
    both = grants(give(TEACHER, ORGANIZATION), give(MANAGER, campus(S1, C1)))
    assert both.allows("school.view", school(S2))
    assert both.allows("user.manage", campus(S1, C1))
    assert not both.allows("user.manage", campus(S1, C2))


def test_inactive_roles_schools_and_campuses_give_nothing():
    retired = RoleInfo(uuid4(), "Old", None, False, frozenset({"school.view"}))
    assert not grants(give(retired, ORGANIZATION)).items
    closed = Hierarchy({}, {C1: S1, C2: S1}, frozenset({S1}), frozenset({C2}))
    assert not grants(give(TEACHER, campus(S1, C1)), hierarchy=closed).items
    assert not grants(give(TEACHER, school(S2)), hierarchy=closed).items


def test_mfa_follows_permissions_not_role_names():
    assert not grants(give(TEACHER, ORGANIZATION)).administrative
    assert grants(give(MANAGER, campus(S1, C1))).administrative


def test_people_can_grant_only_what_they_hold_where_they_hold_it():
    actor = grants(give(MANAGER, school(S1)))
    assert may_grant(actor, TEACHER, campus(S1, C1))
    assert may_grant(actor, MANAGER, school(S1))
    assert not may_grant(actor, TEACHER, school(S2))
    assert not may_grant(actor, TEACHER, ORGANIZATION)
    assert not may_grant(actor, OWNER, school(S1))
    assert not may_grant(grants(give(TEACHER, ORGANIZATION)), TEACHER, school(S1))


def test_whole_account_authority_must_cover_every_place_and_permission():
    actor = grants(give(MANAGER, school(S1)))
    assert has_authority_over(actor, "user.manage", [give(TEACHER, campus(S1, C1))])
    split = [give(TEACHER, school(S1)), give(TEACHER, school(S2))]
    assert not has_authority_over(actor, "user.manage", split)
    assert not has_authority_over(actor, "user.manage", [give(OWNER, school(S1))])
    assert not has_authority_over(actor, "user.manage", [])
    assert has_authority_over(grants(give(OWNER, ORGANIZATION)), "user.manage", [])


def test_a_campus_role_reaches_what_its_school_shares_but_cannot_change_it():
    viewer = RoleInfo(uuid4(), "V", None, True, frozenset({"academic.view", "academic.manage"}))
    at_campus = grants(give(viewer, campus(S1, C1)))
    assert at_campus.holds_in_school("academic.view", S1)
    assert not at_campus.holds_in_school("academic.view", S2)
    assert not at_campus.holds_in_school("section.manage", S1)
    assert not at_campus.allows("academic.manage", school(S1))
    assert grants(give(viewer, ORGANIZATION)).holds_in_school("academic.view", S2)
