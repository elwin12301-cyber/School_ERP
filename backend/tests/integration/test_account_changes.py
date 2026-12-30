"""Story 3: sensitive changes need recent proof of identity (FR-024)."""

from tests.factories import NEW_PASSWORD, PASSWORD, code


def test_password_change(world):
    org = world.org()
    person = org.person("teacher", 0)
    other = org.browser()
    other.post("/auth/sign-in", json={"identifier": person.username, "password": PASSWORD})
    org.stale(person)
    body = {"new_password": NEW_PASSWORD}
    refused = person.browser.put("/me/password", json=body)
    assert refused.json()["code"] == "reauthentication_required"
    wrong = person.browser.post("/me/reauthenticate", json={"password": "wrong"})
    assert wrong.status_code == 401
    assert person.browser.post("/me/reauthenticate", json={"password": PASSWORD}).status_code == 204
    assert person.browser.put("/me/password", json=body).status_code == 200
    assert person.browser.get("/me").status_code == 200
    assert other.get("/me").status_code == 401


def test_confirmation_lasts_ten_minutes(world, time):
    org = world.org()
    person = org.person("teacher", 0)
    time.forward(minutes=9)
    assert person.browser.post("/me/mfa/enrol").status_code == 200
    time.forward(minutes=2)
    assert person.browser.post("/me/mfa/enrol").status_code == 403


def test_confirmation_with_mfa_needs_both(world):
    org = world.org()
    admin = org.person("organization_administrator")
    org.stale(admin)
    url = "/me/reauthenticate"
    assert admin.browser.post(url, json={"password": PASSWORD}).status_code == 422
    assert admin.browser.post(url, json={"code": code()}).status_code == 422
    both = {"password": PASSWORD, "code": code()}
    assert admin.browser.post(url, json=both).status_code == 204
    assert admin.browser.post("/me/mfa/recovery-codes").status_code == 200


def test_email_changes_only_after_verification(world):
    org = world.org()
    person = org.person("teacher", 0)
    new = f"{world.slug()}@example.com"
    org.stale(person)
    assert person.browser.patch("/me", json={"email": new}).status_code == 403
    person.browser.post("/me/reauthenticate", json={"password": PASSWORD})
    assert person.browser.patch("/me", json={"email": new}).json()["email"] == person.email
    world.work()
    token = world.mailbox.last("email_verification", new).token
    assert org.browser().post("/auth/email/verify", json={"token": token}).status_code == 204
    assert person.browser.get("/me").json()["email"] == new
    assert org.browser().post("/auth/email/verify", json={"token": token}).status_code == 400
    assert org.events("email.verified")[-1].old_values == {"email": person.email}


def test_an_address_in_use_is_refused(world):
    org = world.org()
    a, b = org.person("teacher", 0), org.person("teacher", 0)
    assert a.browser.patch("/me", json={"email": b.email.upper()}).status_code == 409


def test_name_and_language(world):
    org = world.org()
    person = org.person("teacher", 0)
    changed = person.browser.patch("/me", json={"full_name": " Renu ", "language": "ta"}).json()
    assert (changed["full_name"], changed["language"]) == ("Renu", "ta")
    assert person.browser.patch("/me", json={"language": "xx"}).status_code == 422
    assert person.browser.patch("/me", json={"username": "other"}).status_code == 422
