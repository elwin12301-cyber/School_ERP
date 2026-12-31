"""Story 4: roles, limits on granting them, and immediate effect (FR-028 to FR-032)."""

from uuid import UUID

import pytest


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def owner(org):
    return org.person("organization_administrator")


def test_administrators_cannot_exceed_their_own_access(org):
    actor = org.person("school_administrator", 0)
    teacher = org.person("teacher", 0)
    url = f"/users/{teacher.id}/assignments"
    refused = (
        org.scope_json(org.role("organization_administrator"), 0),
        org.scope_json(org.role("teacher")),
        org.scope_json(org.role("teacher"), 1),
        org.scope_json(org.custom_role("school.manage"), 0),
    )
    for body in refused:
        assert actor.browser.post(url, json=body).status_code == 403
    assert len(org.events("access.denied")) == 4
    allowed = org.scope_json(org.role("school_administrator"), 0)
    assert actor.browser.post(url, json=allowed).status_code == 201


def test_nobody_changes_their_own_access(org, owner):
    mine = owner.browser.get("/me").json()["assignments"][0]["id"]
    body = org.scope_json(org.role("teacher"), 0)
    assert owner.browser.post(f"/users/{owner.id}/assignments", json=body).status_code == 403
    assert owner.browser.delete(f"/users/{owner.id}/assignments/{mine}").status_code == 403
    role = org.custom_role("school.view", "role.manage", "role.view")
    editor = org.person(role)
    change = {"name": "Mine", "permissions": ["school.view"]}
    assert editor.browser.put(f"/roles/{role}", json=change).status_code == 403


def test_removal_applies_to_the_next_request(org, owner):
    teacher = org.person("teacher", 0)
    assert teacher.browser.get("/schools").status_code == 200
    assignment = teacher.browser.get("/me").json()["assignments"][0]["id"]
    url = f"/users/{teacher.id}/assignments/{assignment}"
    assert owner.browser.delete(url).status_code == 204
    assert teacher.browser.get("/schools").status_code == 403
    assert org.events("assignment.removed")[-1].old_values["role"] == "Teacher"


def test_the_last_organization_administrator_role_stays(org, owner):
    helper = org.person("organization_administrator")
    mine = helper.browser.get("/me").json()["assignments"][0]["id"]
    assert owner.browser.delete(f"/users/{helper.id}/assignments/{mine}").status_code == 204
    # Someone else holding every permission still cannot remove the only administrator.
    everything = [p["code"] for p in owner.browser.get("/permissions").json()]
    rival = org.person(org.custom_role(*everything))
    last = owner.browser.get("/me").json()["assignments"][0]["id"]
    answer = rival.browser.delete(f"/users/{owner.id}/assignments/{last}")
    assert answer.json()["code"] == "last_administrator"
    assert (
        rival.browser.post(f"/users/{owner.id}/deactivate").json()["code"] == "last_administrator"
    )


def test_custom_roles(org, owner):
    body = {"name": "Deputy", "description": "Helps", "permissions": ["school.view", "user.view"]}
    role = owner.browser.post("/roles", json=body).json()
    assert role["standard"] is False and role["permissions"] == body["permissions"]
    deputy = org.person(UUID(role["id"]), 0)
    assert deputy.browser.get("/users").status_code == 200
    body["permissions"] = ["school.view"]
    assert owner.browser.put(f"/roles/{role['id']}", json=body).status_code == 200
    assert deputy.browser.get("/users").status_code == 403
    body["status"] = "inactive"
    assert owner.browser.put(f"/roles/{role['id']}", json=body).status_code == 200
    assert deputy.browser.get("/schools").status_code == 403
    assert owner.browser.post("/roles", json=body).status_code == 409


def test_standard_and_platform_permissions_are_protected(org, owner):
    teacher = org.role("teacher")
    body = {"name": "Teacher", "permissions": ["user.manage"]}
    assert owner.browser.put(f"/roles/{teacher}", json=body).json()["code"] == "standard_role"
    for code in ("platform.organizations", "invented.permission"):
        bad = {"name": "Sneaky", "permissions": [code]}
        assert owner.browser.post("/roles", json=bad).status_code == 422
    listed = {p["code"] for p in owner.browser.get("/permissions").json()}
    assert len(listed) == 42 and not any(c.startswith("platform.") for c in listed)


def test_someone_without_roles_sees_nothing(org):
    nobody = org.person()
    assert nobody.browser.get("/me").json()["permissions"] == []
    for url in ("/schools", "/users", "/roles", "/organization", "/audit-events"):
        assert nobody.browser.get(url).status_code == 403


def test_a_role_cannot_be_given_twice(org, owner):
    teacher = org.person("teacher", 0)
    body = org.scope_json(org.role("teacher"), 0)
    answer = owner.browser.post(f"/users/{teacher.id}/assignments", json=body)
    assert answer.json()["code"] == "already_assigned"
