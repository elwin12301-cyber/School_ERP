"""Story 1: invitations expire, work once and can be replaced or revoked (FR-011)."""

from tests.factories import PASSWORD


def invite(world, org, admin, **changes):
    name = world.slug()
    body = {
        "full_name": "New Teacher",
        "username": name,
        "email": f"{name}@example.com",
        "assignments": [org.scope_json(org.role("teacher"), 0)],
        **changes,
    }
    response = admin.browser.post("/users", json=body)
    assert response.status_code == 201, response.text
    return response.json()["user"], body


def accept(org, token):
    return org.browser().post(
        "/auth/invitations/accept", json={"token": token, "new_password": PASSWORD}
    )


def test_an_invitation_works_once(world):
    org = world.org()
    admin = org.person("organization_administrator")
    _, body = invite(world, org, admin)
    world.work()
    token = world.mailbox.last("invitation", body["email"]).token
    assert accept(org, token).json()["stage"] == "full"
    assert accept(org, token).json()["code"] == "invalid_link"
    assert [e.new_values for e in org.events("invitation.accepted")] == [{"method": "password"}]


def test_an_invitation_expires_after_seven_days(world, time):
    org = world.org()
    admin = org.person("organization_administrator")
    _, body = invite(world, org, admin)
    world.work()
    token = world.mailbox.last("invitation", body["email"]).token
    time.forward(days=7, seconds=1)
    assert accept(org, token).status_code == 400


def test_resending_replaces_the_earlier_link_at_once(world):
    org = world.org()
    admin = org.person("organization_administrator")
    user, body = invite(world, org, admin)
    world.work()
    first = world.mailbox.last("invitation", body["email"]).token
    assert admin.browser.post(f"/users/{user['id']}/invitation").status_code == 202
    assert accept(org, first).status_code == 400
    world.work()
    assert accept(org, world.mailbox.last("invitation", body["email"]).token).status_code == 200


def test_a_revoked_invitation_stops_working(world):
    org = world.org()
    admin = org.person("organization_administrator")
    user, body = invite(world, org, admin)
    world.work()
    token = world.mailbox.last("invitation", body["email"]).token
    assert admin.browser.delete(f"/users/{user['id']}/invitation").status_code == 204
    assert accept(org, token).status_code == 400
    assert admin.browser.get(f"/users/{user['id']}").json()["status"] == "inactive"


def test_an_invitation_belongs_to_one_organization(world):
    a, b = world.org(), world.org()
    _, body = invite(world, a, a.person("organization_administrator"))
    world.work()
    assert accept(b, world.mailbox.last("invitation", body["email"]).token).status_code == 400


def test_the_platform_can_resend_to_a_waiting_administrator(world):
    from tests.factories import onboarding

    admin = world.platform_admin().browser
    created = admin.post("/platform/organizations", json=onboarding(world.slug())).json()
    world.work()
    first = world.mailbox.last("invitation").token
    url = f"/platform/organizations/{created['id']}/invitation"
    assert admin.post(url).status_code == 202
    world.work()
    browser = world.browser(created["slug"])
    old = browser.post("/auth/invitations/accept", json={"token": first, "new_password": PASSWORD})
    assert old.status_code == 400
    new = world.mailbox.last("invitation").token
    ok = browser.post("/auth/invitations/accept", json={"token": new, "new_password": PASSWORD})
    assert ok.status_code == 200
    assert admin.post(url).status_code == 409


def test_a_failed_email_is_retried(world, monkeypatch, time):
    from erp.adapters import email

    org = world.org()
    admin = org.person("organization_administrator")
    working = email.send

    def broken(*_args, **_kwargs):
        raise OSError("mail server down")

    monkeypatch.setattr(email, "send", broken)
    invite(world, org, admin)
    world.work()
    monkeypatch.setattr(email, "send", working)
    from sqlalchemy import text

    from erp.core.tenancy import tenant_transaction

    with tenant_transaction(org.id) as db:
        job = db.execute(text("SELECT status, attempts, last_error FROM jobs")).one()
        assert tuple(job) == ("queued", 1, "OSError")
        db.execute(text("UPDATE jobs SET run_after = now()"))
    world.work()
    assert world.mailbox.count("invitation") == 1
