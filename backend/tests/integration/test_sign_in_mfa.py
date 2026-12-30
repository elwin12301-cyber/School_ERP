"""Stories 1, 3 and 6: password sign-in and MFA (FR-013, FR-021)."""

from sqlalchemy import text

from erp.core.tenancy import tenant_transaction
from tests.factories import PASSWORD, code


def sign_in(org, person, password=PASSWORD, browser=None, identifier=None):
    browser = browser or org.browser()
    response = browser.post(
        "/auth/sign-in", json={"identifier": identifier or person.username, "password": password}
    )
    return browser, response


def test_username_or_verified_email(world):
    org = world.org()
    person = org.person("teacher", 0)
    for identifier in (person.username.upper(), person.email.upper()):
        browser, response = sign_in(org, person, identifier=identifier)
        assert response.json() == {"stage": "full", "required_steps": []}
        assert browser.get("/me").json()["id"] == str(person.id)
    with tenant_transaction(org.id) as db:
        db.execute(text("UPDATE users SET email_verified_at = NULL"))
    assert sign_in(org, person, identifier=person.email)[1].status_code == 401


def test_cookie_is_protected(world):
    org = world.org()
    _, response = sign_in(org, org.person("teacher", 0))
    cookie = next(c for c in response.headers.get_list("set-cookie") if c.startswith("session="))
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie and "Domain" not in cookie


def test_mfa_is_needed_before_anything_else(world):
    org = world.org()
    admin = org.person("organization_administrator")
    browser, response = sign_in(org, admin)
    assert response.json() == {"stage": "mfa_required", "required_steps": ["verify_mfa"]}
    early = browser.cookies["session"]
    for method, url in (
        ("GET", "/me"),
        ("GET", "/users"),
        ("POST", "/me/mfa/enrol"),
        ("PUT", "/me/password"),
    ):
        body = {"new_password": "Something-Long-55"} if method == "PUT" else None
        refused = browser.request(method, url, json=body)
        assert refused.json()["code"] == "sign_in_incomplete", url
    confirm = browser.post("/me/mfa/confirm", json={"code": code()})
    assert confirm.status_code == 403

    assert browser.post("/auth/mfa/verify", json={"code": "000000"}).status_code == 401
    assert browser.post("/auth/mfa/verify", json={"code": code()}).json()["stage"] == "full"
    assert browser.get("/me").status_code == 200
    # The token from before MFA must not have gained anything.
    old = org.browser()
    old.cookies.set("session", early)
    assert old.get("/me").status_code == 401


def test_a_code_works_once(world):
    org = world.org()
    admin = org.person("organization_administrator")
    used = code()
    first, _ = sign_in(org, admin)
    assert first.post("/auth/mfa/verify", json={"code": used}).status_code == 200
    second, _ = sign_in(org, admin)
    assert second.post("/auth/mfa/verify", json={"code": used}).status_code == 401


def test_code_guessing_is_limited(world):
    org = world.org()
    admin = org.person("organization_administrator")
    for _ in range(5):
        browser, _ = sign_in(org, admin)
        assert browser.post("/auth/mfa/verify", json={"code": "000000"}).status_code == 401
    browser, _ = sign_in(org, admin)
    blocked = browser.post("/auth/mfa/verify", json={"code": code()})
    assert blocked.json()["code"] == "account_blocked"


def test_administrators_must_enrol(world):
    org = world.org()
    admin = org.person("organization_administrator", mfa_on=False)
    browser, response = sign_in(org, admin)
    assert response.json()["required_steps"] == ["enrol_mfa"]
    assert browser.get("/users").json()["code"] == "sign_in_incomplete"
    assert browser.post("/me/mfa/confirm", json={"code": "123456"}).status_code == 422
    secret = browser.post("/me/mfa/enrol").json()["secret"]
    assert browser.post("/me/mfa/confirm", json={"code": code(secret)}).status_code == 200
    assert browser.get("/users").status_code == 200


def test_gaining_an_administrative_role_requires_mfa_at_once(world):
    org = world.org()
    owner = org.person("organization_administrator")
    teacher = org.person("teacher", 0)
    assert teacher.browser.get("/me").status_code == 200
    role = org.scope_json(org.role("school_administrator"), 0)
    assert owner.browser.post(f"/users/{teacher.id}/assignments", json=role).status_code == 201
    assert teacher.browser.get("/users").json()["code"] == "sign_in_incomplete"


def test_secrets_are_not_stored_readably(world):
    org = world.org()
    teacher = org.person("teacher", 0)
    secret = teacher.browser.post("/me/mfa/enrol").json()["secret"]
    codes = teacher.browser.post("/me/mfa/confirm", json={"code": code(secret)}).json()["codes"]
    with tenant_transaction(org.id) as db:
        stored = ""
        for table in ("totp_credentials", "recovery_codes", "sessions", "password_credentials"):
            for row in db.execute(text(f"SELECT * FROM {table}")):
                stored += " ".join(
                    bytes(v).decode("latin1") if isinstance(v, memoryview | bytes) else str(v)
                    for v in row
                )
    assert secret not in stored
    assert codes[0].replace("-", "") not in stored
    assert teacher.token not in stored


def test_weak_and_personal_passwords_are_refused(world):
    org = world.org()
    teacher = org.person("teacher", 0)
    for bad, status in (("Tiny#9", 422), ("password12345", 422), (teacher.email, 422)):
        response = teacher.browser.put("/me/password", json={"new_password": bad})
        assert response.status_code == status, bad
        assert bad not in response.text


def test_leaked_passwords(monkeypatch):
    import hashlib

    import httpx

    from erp.adapters import password_check
    from erp.core.settings import get_settings

    monkeypatch.setattr(get_settings(), "pwned_passwords_enabled", True)
    digest = hashlib.sha1(b"leaked-password-x", usedforsecurity=False).hexdigest().upper()
    seen = []

    def get(url, **_kwargs):
        seen.append(url)
        text_ = f"{digest[5:]}:12\r\n{'0' * 35}:0"
        return httpx.Response(200, text=text_, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", get)
    assert password_check.is_known("leaked-password-x")
    assert not password_check.is_known("not-leaked-password-y")
    assert seen[0].endswith(digest[:5]) and digest[5:] not in seen[0]

    def offline(url, **_kwargs):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(httpx, "get", offline)
    assert password_check.is_known("password12345")
    assert not password_check.is_known("leaked-password-x")
