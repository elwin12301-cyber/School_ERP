"""Story 6: managing the second factor (FR-021, FR-024)."""

from tests.factories import PASSWORD, code


def enrol(person):
    secret = person.browser.post("/me/mfa/enrol").json()["secret"]
    codes = person.browser.post("/me/mfa/confirm", json={"code": code(secret)}).json()["codes"]
    return secret, codes


def start(org, person):
    browser = org.browser()
    body = {"identifier": person.username, "password": PASSWORD}
    assert browser.post("/auth/sign-in", json=body).json()["stage"] == "mfa_required"
    return browser


def test_optional_mfa_and_single_use_recovery_codes(world):
    org = world.org()
    person = org.person("teacher", 0)
    _, codes = enrol(person)
    url = "/auth/mfa/verify"
    assert start(org, person).post(url, json={"code": codes[0].upper()}).status_code == 200
    assert start(org, person).post(url, json={"code": codes[0]}).status_code == 401
    new = person.browser.post("/me/mfa/recovery-codes").json()["codes"]
    assert start(org, person).post(url, json={"code": codes[1]}).status_code == 401
    assert start(org, person).post(url, json={"code": new[0]}).status_code == 200
    assert person.browser.delete("/me/mfa").status_code == 204
    body = {"identifier": person.username, "password": PASSWORD}
    assert org.browser().post("/auth/sign-in", json=body).json()["stage"] == "full"


def test_mandatory_mfa_cannot_be_turned_off_but_can_be_replaced(world, time):
    org = world.org()
    admin = org.person("organization_administrator")
    assert admin.browser.delete("/me/mfa").json()["code"] == "mfa_mandatory"
    secret = admin.browser.post("/me/mfa/enrol").json()["secret"]
    # Until the new one is confirmed, the old one still works.
    old = start(org, admin)
    assert old.post("/auth/mfa/verify", json={"code": code()}).status_code == 200
    confirmed = admin.browser.post("/me/mfa/confirm", json={"code": code(secret)})
    assert confirmed.status_code == 200
    time.forward(minutes=1)
    assert start(org, admin).post("/auth/mfa/verify", json={"code": code()}).status_code == 401
    new = start(org, admin).post("/auth/mfa/verify", json={"code": code(secret)})
    assert new.status_code == 200


def test_changes_need_recent_confirmation(world):
    org = world.org()
    admin = org.person("organization_administrator")
    org.stale(admin)
    for method, url in (
        ("POST", "/me/mfa/enrol"),
        ("POST", "/me/mfa/recovery-codes"),
        ("DELETE", "/me/mfa"),
        ("DELETE", "/me/google"),
    ):
        answer = admin.browser.request(method, url)
        assert answer.json()["code"] == "reauthentication_required", url


def test_reset_by_another_administrator(world):
    org = world.org()
    a, b = (org.person("organization_administrator") for _ in range(2))
    url = f"/users/{b.id}/reset-mfa"
    assert a.browser.post(url, json={}).status_code == 422
    assert a.browser.post(url, json={"reason": "Lost phone, met in person"}).status_code == 204
    assert b.browser.get("/me").status_code == 401
    browser = org.browser()
    body = {"identifier": b.username, "password": PASSWORD}
    assert browser.post("/auth/sign-in", json=body).json()["required_steps"] == ["enrol_mfa"]
    assert org.events("mfa.admin_reset")[-1].new_values["reason"].startswith("Lost phone")


def test_the_platform_resets_only_a_sole_administrator(world):
    org = world.org()
    platform = world.platform_admin().browser
    a, b = (org.person("organization_administrator") for _ in range(2))
    teacher = org.person("teacher", 0)
    url = "/platform/organizations/{}/users/{}/reset-mfa"
    body = {"reason": "Identity checked by phone"}
    two = platform.post(url.format(org.id, a.id), json=body)
    assert two.json()["code"] == "other_administrators_exist"
    assert platform.post(url.format(org.id, teacher.id), json=body).status_code == 404
    b.browser.post(f"/users/{a.id}/deactivate")
    assert platform.post(url.format(org.id, b.id), json=body).status_code == 204
    assert b.browser.get("/me").status_code == 401
    assert org.events("mfa.admin_reset")[-1].actor_type == "platform"
