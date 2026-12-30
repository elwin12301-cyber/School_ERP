"""Story 7: suspending and restoring customers (FR-006)."""

from tests.factories import PASSWORD
from tests.isolation.test_all_operations import state

REASON = {"reason": "Contract ended"}


def test_organization(world):
    org, other = world.org(), world.org()
    admin = world.platform_admin().browser
    person, bystander = org.person("teacher", 0), other.person("teacher", 0)
    before = state(org)
    url = f"/platform/organizations/{org.id}"
    assert admin.post(f"{url}/suspend", json={}).status_code == 422
    suspended = admin.post(f"{url}/suspend", json=REASON).json()
    assert (suspended["status"], suspended["status_reason"]) == ("suspended", "Contract ended")
    for answer in (
        person.browser.get("/me"),
        org.browser().get("/auth/context"),
        org.browser().post(
            "/auth/sign-in", json={"identifier": person.username, "password": PASSWORD}
        ),
    ):
        assert answer.json()["code"] == "organization_suspended"
        assert "Contract" not in answer.text
    assert bystander.browser.get("/me").status_code == 200
    assert admin.post(f"{url}/suspend", json=REASON).status_code == 409

    assert admin.post(f"{url}/reactivate", json={"reason": "Renewed"}).status_code == 200
    after = state(org)
    after.pop("organizations"), before.pop("organizations")  # its updated_at has changed
    assert after == before
    assert person.browser.get("/me").status_code == 401
    body = {"identifier": person.username, "password": PASSWORD}
    assert org.browser().post("/auth/sign-in", json=body).status_code == 200
    assert org.events("organization.suspended") and org.events("organization.reactivated")
    history = admin.get("/platform/audit-events", params={"target_id": str(org.id)}).json()
    assert [e["action"] for e in history["items"]] == [
        "organization.reactivated",
        "organization.suspended",
    ]


def test_one_school(world):
    org = world.org()
    admin = world.platform_admin().browser
    owner = org.person("organization_administrator")
    here, there = org.person("teacher", 0), org.person("teacher", 1)
    school = org.schools[0].id
    url = f"/platform/organizations/{org.id}/schools/{school}"
    assert admin.post(f"{url}/suspend", json=REASON).status_code == 200
    assert here.browser.get("/schools").status_code == 403
    assert there.browser.get("/schools").status_code == 200
    shown = {s["id"]: s["status"] for s in owner.browser.get("/schools").json()}
    assert shown[str(school)] == "suspended"

    lift = owner.browser.patch(f"/schools/{school}", json={"status": "active"})
    assert lift.json()["code"] == "school_suspended"
    campus = org.schools[0].campuses[0]
    assert owner.browser.patch(f"/campuses/{campus}", json={"name": "x"}).status_code == 409
    assert admin.post(f"{url}/reactivate", json=REASON).status_code == 200
    assert here.browser.get("/schools").status_code == 200


def test_the_platform_itself_cannot_be_suspended(world):
    platform = world.platform()
    admin = world.platform_admin().browser
    url = f"/platform/organizations/{platform.id}/suspend"
    assert admin.post(url, json=REASON).status_code == 404
