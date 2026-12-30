"""Story 8: every action named in FR-033 is recorded, at once (FR-034, SC-006)."""

import time as real_time

from erp.core import clock
from tests.factories import NEW_PASSWORD, PASSWORD, code, onboarding
from tests.integration.test_google import FakeGoogle, journey

EXPECTED = {
    "session.sign_in",
    "session.sign_out",
    "session.blocked",
    "session.ended_all",
    "password.changed",
    "password.reset_requested",
    "password.reset",
    "password.admin_reset",
    "mfa.enabled",
    "mfa.disabled",
    "mfa.failed",
    "mfa.recovery_codes_replaced",
    "mfa.admin_reset",
    "google.linked",
    "google.unlinked",
    "invitation.requested",
    "invitation.accepted",
    "invitation.revoked",
    "user.created",
    "user.updated",
    "user.deactivated",
    "user.reactivated",
    "role.created",
    "role.updated",
    "assignment.created",
    "assignment.removed",
    "school.created",
    "school.updated",
    "campus.created",
    "campus.updated",
    "organization.created",
    "organization.updated",
    "organization.suspended",
    "organization.reactivated",
    "school.suspended",
    "school.reactivated",
    "access.denied",
    "isolation.address_mismatch",
}


def test_every_listed_action(app, world, monkeypatch):
    platform = world.platform_admin().browser
    slug = world.slug()
    created = platform.post("/platform/organizations", json=onboarding(slug)).json()
    org = world.org()
    org.id, org.slug = type(org.id)(created["id"]), slug
    org.schools = [type(org.schools[0])(type(org.id)(created["schools"][0]["id"]), [])]
    owner = org.person("organization_administrator").browser
    teacher = org.person("teacher", 0)
    leaver = org.person("teacher", 0)
    base = f"/users/{teacher.id}"

    bad = {"identifier": leaver.username, "password": "wrong"}
    for _ in range(5):
        org.browser().post("/auth/sign-in", json=bad)
    fake = FakeGoogle(monkeypatch)
    journey(app, fake, teacher.browser, "link")
    teacher.browser.delete("/me/google")
    secret = teacher.browser.post("/me/mfa/enrol").json()["secret"]
    teacher.browser.post("/me/mfa/confirm", json={"code": code(secret)})
    teacher.browser.post("/me/mfa/recovery-codes")
    teacher.browser.post("/me/reauthenticate", json={"password": PASSWORD, "code": "000000"})
    teacher.browser.delete("/me/mfa")
    teacher.browser.put("/me/password", json={"new_password": NEW_PASSWORD})
    teacher.browser.get("/users")
    org.browser().post("/auth/password/forgot", json={"identifier": teacher.username})
    world.work()
    token = world.mailbox.last("password_reset").token
    body = {"token": token, "new_password": PASSWORD}
    org.browser().post("/auth/password/reset", json=body)
    signed_in = org.browser()
    good = {"identifier": teacher.username, "password": PASSWORD}
    signed_in.post("/auth/sign-in", json=good)
    signed_in.post("/auth/sign-out")
    leaver.browser.delete("/me/sessions")

    owner.patch(base, json={"full_name": "Renamed"})
    owner.post(f"{base}/reset-access")
    owner.post(f"{base}/reset-mfa", json={"reason": "lost phone"})
    owner.post(f"{base}/deactivate")
    owner.post(f"{base}/reactivate")
    new = {
        "full_name": "N",
        "username": "new.one",
        "email": f"{slug}@example.com",
        "assignments": [org.scope_json(org.role("teacher"), 0)],
    }
    invited = owner.post("/users", json=new).json()["user"]
    owner.delete(f"/users/{invited['id']}/invitation")
    second = {**new, "username": "new.two", "email": f"two{slug}@example.com"}
    owner.post("/users", json=second)
    world.work()
    token = world.mailbox.last("invitation", second["email"]).token
    accept = {"token": token, "new_password": NEW_PASSWORD}
    org.browser().post("/auth/invitations/accept", json=accept)
    role = owner.post("/roles", json={"name": "R", "permissions": []}).json()
    owner.put(f"/roles/{role['id']}", json={"name": "R2", "permissions": []})
    given = owner.post(f"{base}/assignments", json=org.scope_json(org.role("librarian"), 0)).json()
    owner.delete(f"{base}/assignments/{given['id']}")
    owner.patch("/organization", json={"name": "Renamed"})
    school = owner.post("/schools", json={"name": "S2", "campus_name": "C"}).json()
    owner.patch(f"/schools/{school['id']}", json={"name": "S3"})
    owner.patch(f"/campuses/{school['campuses'][0]['id']}", json={"name": "C2"})
    copied = world.org().browser()
    copied.cookies.set("session", owner.cookies["session"])
    copied.get("/me")
    reason = {"reason": "testing"}
    url = f"/platform/organizations/{org.id}"
    for path in (f"{url}/schools/{school['id']}", url):
        platform.post(f"{path}/suspend", json=reason)
        started = real_time.monotonic()
        assert platform.post(f"{path}/reactivate", json=reason).status_code == 200
    events = org.events()
    assert real_time.monotonic() - started < 60
    assert EXPECTED - {e.action for e in events} == set()
    for event in events:
        assert event.organization_id == org.id and event.actor_label and event.result
        assert abs((clock.now() - event.occurred_at).total_seconds()) < 300
    for action in ("user.updated", "school.updated", "role.updated", "organization.updated"):
        event = next(e for e in events if e.action == action)
        assert event.old_values and event.new_values
