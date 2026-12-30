"""Story 3: recovering access (FR-016, FR-017, FR-030)."""

from tests.factories import NEW_PASSWORD, PASSWORD


def forgot(org, identifier):
    return org.browser().post("/auth/password/forgot", json={"identifier": identifier})


def reset(org, token, password=NEW_PASSWORD):
    body = {"token": token, "new_password": password}
    return org.browser().post("/auth/password/reset", json=body)


def signs_in(org, person, password):
    body = {"identifier": person.username, "password": password}
    return org.browser().post("/auth/sign-in", json=body)


def test_reset_by_email(world):
    org = world.org()
    admin = org.person("organization_administrator")
    assert forgot(org, admin.email).status_code == 202
    world.work()
    token = world.mailbox.last("password_reset").token
    assert reset(org, token).status_code == 204
    assert admin.browser.get("/me").status_code == 401
    assert reset(org, token, "Another-Password-99").status_code == 400
    # MFA still applies after a reset.
    assert signs_in(org, admin, NEW_PASSWORD).json()["stage"] == "mfa_required"
    assert signs_in(org, admin, PASSWORD).status_code == 401


def test_links_last_thirty_minutes(world, time):
    org = world.org()
    person = org.person("teacher", 0)
    forgot(org, person.username)
    world.work()
    time.forward(minutes=30, seconds=1)
    assert reset(org, world.mailbox.last("password_reset").token).status_code == 400


def test_the_answer_never_reveals_who_exists(world):
    org = world.org()
    org.person("teacher", 0, email="known@example.com")
    known, unknown = forgot(org, "known@example.com"), forgot(org, "unknown@example.com")
    assert (known.status_code, known.text) == (unknown.status_code, unknown.text)
    world.work()
    assert world.mailbox.count("password_reset") == 1


def test_only_a_few_reset_emails_are_sent(world):
    org = world.org()
    person = org.person("teacher", 0)
    for _ in range(6):
        forgot(org, person.username)
    world.work()
    assert world.mailbox.count("password_reset") == 3


def test_unverified_and_inactive_users_get_no_email(world):
    org = world.org()
    inactive = org.person("teacher", 0, status="inactive")
    no_email = org.person("teacher", 0, email=False)
    for person in (inactive, no_email):
        forgot(org, person.username)
    world.work()
    assert world.mailbox == []


def test_staff_without_email_get_a_temporary_password(world, time):
    org = world.org()
    admin = org.person("school_administrator", 0)
    driver = org.person("transport_staff", 0, 0, email=False)
    answer = admin.browser.post(f"/users/{driver.id}/reset-access").json()
    assert answer["method"] == "temporary_password"
    assert driver.browser.get("/me").status_code == 401
    temporary = answer["temporary_password"]
    browser = org.browser()
    body = {"identifier": driver.username, "password": temporary}
    first = browser.post("/auth/sign-in", json=body)
    assert first.json()["required_steps"] == ["change_password"]
    assert browser.get("/schools").status_code == 403
    same = browser.put("/me/password", json={"new_password": temporary})
    assert same.status_code == 422
    changed = browser.put("/me/password", json={"new_password": NEW_PASSWORD})
    assert changed.json()["stage"] == "full"
    assert browser.get("/schools").status_code == 200

    again = admin.browser.post(f"/users/{driver.id}/reset-access").json()["temporary_password"]
    time.forward(hours=72, seconds=1)
    assert signs_in(org, driver, again).status_code == 401


def test_staff_with_email_get_a_link(world):
    org = world.org()
    admin = org.person("school_administrator", 0)
    teacher = org.person("teacher", 0)
    answer = admin.browser.post(f"/users/{teacher.id}/reset-access").json()
    assert answer == {"method": "email", "temporary_password": None}
    world.work()
    assert reset(org, world.mailbox.last("password_reset", teacher.email).token).status_code == 204


def test_nobody_can_reset_someone_with_wider_access(world):
    org = world.org()
    lesser = org.person("school_administrator", 0)
    # Both work at the same school, so the target is visible, but one of them has wider access.
    owner = org.person("organization_administrator")
    owner_at_school = org.scope_json(org.role("teacher"), 0)
    second_owner = org.person("organization_administrator")
    url = f"/users/{owner.id}/assignments"
    assert second_owner.browser.post(url, json=owner_at_school).status_code == 201
    for action, body in (
        ("reset-access", None),
        ("reset-mfa", {"reason": "lost phone"}),
        ("deactivate", None),
    ):
        answer = lesser.browser.post(f"/users/{owner.id}/{action}", json=body)
        assert answer.status_code == 403, action
    assert (
        lesser.browser.patch(f"/users/{owner.id}", json={"email": "x@example.com"}).status_code
        == 403
    )
    assert org.events("access.denied")
    assert owner.browser.get("/me").status_code == 200


def test_people_working_at_two_schools_need_wider_authority(world):
    org = world.org()
    lesser = org.person("school_administrator", 0)
    owner = org.person("organization_administrator")
    shared = org.person("teacher", 0)
    second = org.scope_json(org.role("teacher"), 1)
    owner.browser.post(f"/users/{shared.id}/assignments", json=second)
    assert lesser.browser.post(f"/users/{shared.id}/reset-access").status_code == 403
    assert owner.browser.post(f"/users/{shared.id}/reset-access").status_code == 200
