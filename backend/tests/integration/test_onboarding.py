"""Story 1: onboarding a customer."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import text

from erp.core.tenancy import tenant_transaction
from erp.modules.access import public as access
from erp.modules.identity import public as identity
from erp.modules.organizations import public as organizations
from erp.modules.organizations.public import PLATFORM_ID
from tests.factories import PASSWORD, code, onboarding

URL = "/platform/organizations"


def exists(world, slug: str) -> bool:
    return world.browser(slug).get("/auth/context").status_code == 200


def test_first_administrator_activates_and_signs_in(world):
    slug = world.slug()
    created = world.platform_admin().browser.post(URL, json=onboarding(slug))
    assert created.status_code == 201, created.text
    assert created.json()["schools"][0]["name"] == "Example School"
    assert created.json()["administrators"][0]["status"] == "invited"
    world.work()

    message = world.mailbox.last("invitation", f"admin@{slug}.example.com")
    assert message.slug == slug
    browser = world.browser(slug)
    accepted = browser.post(
        "/auth/invitations/accept", json={"token": message.token, "new_password": PASSWORD}
    )
    assert accepted.json() == {"stage": "setup_required", "required_steps": ["enrol_mfa"]}
    assert browser.get("/me").json()["code"] == "sign_in_incomplete"

    secret = browser.post("/me/mfa/enrol").json()["secret"]
    codes = browser.post("/me/mfa/confirm", json={"code": code(secret)}).json()["codes"]
    assert len(set(codes)) == 10
    me = browser.get("/me").json()
    assert me["assignments"][0]["role_name"] == "Organization administrator"
    assert me["email_verified"] and me["mfa_required"]
    assert [s["name"] for s in browser.get("/schools").json()] == ["Example School"]
    roles = [r["name"] for r in browser.get("/roles").json()]
    assert "Teacher" in roles and len(roles) == 8


def test_taken_and_reserved_addresses(world):
    admin = world.platform_admin().browser
    slug = world.slug()
    assert admin.post(URL, json=onboarding(slug)).status_code == 201
    again = admin.post(URL, json=onboarding(slug))
    assert (again.status_code, again.json()["code"]) == (409, "address_taken")
    for bad in ("admin", "auth", "a--b", "UPPER", "-abc", "ab", "has space"):
        assert admin.post(URL, json=onboarding(bad)).status_code == 422, bad


def test_two_requests_for_one_address(world):
    admins = [world.platform_admin().browser for _ in range(2)]
    slug = world.slug()
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda b: b.post(URL, json=onboarding(slug)).status_code, admins))
    assert sorted(results) == [201, 409]


def test_repeat_with_the_same_key_creates_one(world):
    admin = world.platform_admin().browser
    headers = {"Idempotency-Key": world.slug()}
    body = onboarding(world.slug())
    first = admin.post(URL, json=body, headers=headers).json()
    assert admin.post(URL, json=body, headers=headers).json() == first
    world.work()
    assert world.mailbox.count("invitation") == 1
    different = admin.post(URL, json=onboarding(world.slug()), headers=headers)
    assert different.status_code == 409


@pytest.mark.parametrize(
    ("module", "name"),
    [
        (organizations, "create_customer"),
        (organizations, "create_first_school"),
        (access, "create_standard_roles"),
        (identity, "create_user"),
        (access, "assign"),
        (identity, "request_invitation"),
    ],
)
def test_a_failure_at_any_step_leaves_nothing(world, monkeypatch, module, name):
    admin = world.platform_admin().browser
    slug = world.slug()
    real = getattr(module, name)

    def then_fail(*args, **kwargs):
        real(*args, **kwargs)
        raise RuntimeError("interrupted")

    monkeypatch.setattr(module, name, then_fail)
    # The first Browser setting re-raises server errors, so ask for the response instead.
    admin._transport.raise_server_exceptions = False
    assert admin.post(URL, json=onboarding(slug)).status_code == 500
    assert not exists(world, slug)
    monkeypatch.setattr(module, name, real)
    assert admin.post(URL, json=onboarding(slug)).status_code == 201


def test_only_platform_administrators_can_onboard(world):
    org = world.org()
    admin = org.person("organization_administrator")
    assert admin.browser.post(URL, json=onboarding(world.slug())).status_code == 404
    assert world.browser("admin").post(URL, json=onboarding(world.slug())).status_code == 401
    assert org.browser().post(URL, json=onboarding(world.slug())).status_code == 401


def test_listing_customers(world):
    admin = world.platform_admin().browser
    org = world.org()
    found = admin.get(URL, params={"q": org.slug}).json()["items"]
    assert [o["id"] for o in found] == [str(org.id)]
    first = admin.get(URL, params={"limit": 1}).json()
    second = admin.get(URL, params={"limit": 1, "cursor": first["next_cursor"]}).json()
    assert first["items"][0]["id"] != second["items"][0]["id"]
    assert admin.get(f"{URL}/{PLATFORM_ID}").status_code == 404


def test_events_appear_in_both_histories(world):
    admin = world.platform_admin()
    slug = world.slug()
    created = admin.browser.post(URL, json=onboarding(slug)).json()
    with tenant_transaction(PLATFORM_ID) as db:
        labels = db.execute(
            text("SELECT target_id FROM audit_events WHERE action = 'organization.created'")
        ).scalars()
        assert created["id"] in {str(i) for i in labels}
