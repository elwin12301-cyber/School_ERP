"""Story 2: altered requests give no access and leave a record (FR-009, FR-033)."""

import pytest


def test_a_copied_cookie_is_useless_at_another_address(world):
    a, b = world.org(), world.org()
    person = a.person("organization_administrator")
    elsewhere = b.browser()
    elsewhere.cookies.set("session", person.token)
    for url in ("/me", "/users", "/auth/context"):
        assert elsewhere.get(url).status_code == 401
        elsewhere.cookies.set("session", person.token)
    events = a.events("isolation.address_mismatch")
    assert len(events) == 3 and events[0].actor_user_id == person.id
    assert b.events() == []
    assert person.browser.get("/me").status_code == 200


def test_supplied_organization_identifiers_are_refused(world):
    a, b = world.org(), world.org()
    browser = a.person("organization_administrator").browser
    assert browser.get("/users", params={"organization_id": str(b.id)}).status_code == 422
    assert browser.get("/users", headers={"X-Tenant-ID": str(b.id)}).status_code == 422
    body = {"name": "x", "campus_name": "y", "organization_id": str(b.id)}
    assert browser.post("/schools", json=body).status_code == 422
    assert len(a.events("isolation.organization_supplied")) == 3


@pytest.mark.parametrize("origin", [None, "null", "http://evil.example", "other"])
def test_changes_need_the_exact_origin(world, origin):
    a, b = world.org(), world.org()
    browser = a.person("organization_administrator").browser
    if origin is None:
        del browser.headers["Origin"]
    else:
        browser.headers["Origin"] = f"http://{b.slug}.erp.test" if origin == "other" else origin
    refused = browser.patch("/organization", json={"name": "Changed"})
    assert refused.json()["code"] == "origin_mismatch"
    assert len(a.events("isolation.origin_mismatch")) == 1
    assert browser.get("/organization").json()["name"] != "Changed"


def test_unknown_addresses(app, world):
    from fastapi.testclient import TestClient

    a = world.org()
    for host in ("nobody.erp.test", "erp.test", f"x.{a.slug}.erp.test", "evil.example", ""):
        with TestClient(app, base_url="http://erp.test/api/v1") as client:
            response = client.get("/auth/context", headers={"Host": host})
            assert response.status_code == 404, host
    with TestClient(app, base_url="http://auth.erp.test/api/v1") as client:
        assert client.get("/auth/context").status_code == 404


def test_the_callback_exists_only_on_the_shared_address(world):
    assert world.org().browser().get("/auth/google/callback").status_code == 404
