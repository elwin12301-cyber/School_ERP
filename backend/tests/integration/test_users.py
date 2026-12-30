"""Story 4: managing staff (FR-011, FR-025)."""

import pytest

from tests.factories import NEW_PASSWORD, PASSWORD


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def owner(org):
    return org.person("organization_administrator")


def new_user(org, username, **changes):
    return {
        "full_name": "New Person",
        "username": username,
        "assignments": [org.scope_json(org.role("teacher"), 0)],
        **changes,
    }


def test_a_user_without_email_starts_with_a_temporary_password(org, owner):
    created = owner.browser.post("/users", json=new_user(org, "ravi.driver")).json()
    assert created["user"]["status"] == "invited"
    browser = org.browser()
    body = {"identifier": "ravi.driver", "password": created["temporary_password"]}
    assert browser.post("/auth/sign-in", json=body).json()["required_steps"] == ["change_password"]
    assert browser.put("/me/password", json={"new_password": NEW_PASSWORD}).status_code == 200
    url = f"/users/{created['user']['id']}"
    assert owner.browser.get(url).json()["status"] == "active"


def test_a_repeated_request_does_not_show_the_password_again(org, owner):
    headers = {"Idempotency-Key": "abc"}
    body = new_user(org, "once.only")
    first = owner.browser.post("/users", json=body, headers=headers).json()
    second = owner.browser.post("/users", json=body, headers=headers).json()
    assert first["user"]["id"] == second["user"]["id"]
    assert first["temporary_password"] and second["temporary_password"] is None


def test_details_must_be_unique_and_valid(org, owner):
    owner.browser.post("/users", json=new_user(org, "taken.name", email="taken@example.com"))
    clash = owner.browser.post("/users", json=new_user(org, "TAKEN.name"))
    assert clash.json()["code"] == "username_taken"
    clash = owner.browser.post("/users", json=new_user(org, "free", email="Taken@example.com"))
    assert clash.json()["code"] == "email_taken"
    for bad in (
        new_user(org, "has@sign"),
        new_user(org, "ab"),
        new_user(org, "ok.name", email="nope"),
        new_user(org, "ok.name", assignments=[]),
    ):
        assert owner.browser.post("/users", json=bad).status_code == 422


def test_creating_users_is_limited_to_the_actors_scope(org):
    actor = org.person("school_administrator", 0)
    wrong = new_user(org, "elsewhere", assignments=[org.scope_json(org.role("teacher"), 1)])
    assert actor.browser.post("/users", json=wrong).status_code == 403
    assert actor.browser.post("/users", json=new_user(org, "here.ok")).status_code == 201


def test_search(org, owner):
    org.person("teacher", 0, name="Meena Kumari")
    org.person("teacher", 1, name="Rahul 100% Verma")
    find = lambda **q: [  # noqa: E731
        u["full_name"] for u in owner.browser.get("/users", params=q).json()["items"]
    ]
    assert find(q="meena") == ["Meena Kumari"]
    assert find(q="100%") == ["Rahul 100% Verma"]
    assert find(q="%zzz") == []
    assert find(school_id=str(org.schools[1].id)) == ["Rahul 100% Verma"]
    assert len(find(limit=2)) == 2


def test_deactivation_ends_access_and_keeps_history(org, owner):
    teacher = org.person("teacher", 0)
    assert owner.browser.post(f"/users/{teacher.id}/deactivate").json()["status"] == "inactive"
    assert teacher.browser.get("/me").status_code == 401
    body = {"identifier": teacher.username, "password": PASSWORD}
    assert org.browser().post("/auth/sign-in", json=body).status_code == 401
    assert owner.browser.post(f"/users/{teacher.id}/deactivate").status_code == 409
    restored = owner.browser.post(f"/users/{teacher.id}/reactivate").json()
    assert restored["status"] == "active" and restored["assignments"]
    assert org.browser().post("/auth/sign-in", json=body).status_code == 200


def test_a_changed_email_must_be_proved_again(world, org, owner):
    teacher = org.person("teacher", 0)
    new = f"{world.slug()}@example.com"
    changed = owner.browser.patch(f"/users/{teacher.id}", json={"email": new})
    assert changed.json()["email"] == new
    body = {"identifier": new, "password": PASSWORD}
    assert org.browser().post("/auth/sign-in", json=body).status_code == 401
    world.work()
    token = world.mailbox.last("email_verification", new).token
    assert org.browser().post("/auth/email/verify", json={"token": token}).status_code == 204
    assert org.browser().post("/auth/sign-in", json=body).status_code == 200
