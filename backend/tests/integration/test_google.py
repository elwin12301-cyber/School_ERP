"""Story 5: Google sign-in, against a simulated Google (FR-018 to FR-020)."""

import time as real_time
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient
from joserfc import jwt
from joserfc.jwk import KeySet, RSAKey

from erp.adapters import google as adapter
from tests.factories import NEW_PASSWORD, PASSWORD, code


class FakeGoogle:
    """Signs real ID tokens, so the adapter's own checks run unchanged."""

    def __init__(self, monkeypatch) -> None:
        self.key = RSAKey.generate_key(2048, {"kid": "one"})
        self.signing_key = self.key
        self.account = {"sub": "g-1", "email": "x@example.com", "email_verified": True}
        self.changes: dict = {}
        self.challenges: list[str] = []
        self.verifiers: list[str] = []
        self.nonce = ""
        monkeypatch.setattr(adapter.OAuth2Client, "fetch_token", self.fetch)
        real = httpx.get

        def get(url, **kwargs):
            if "certs" not in url:
                return real(url, **kwargs)
            keys = KeySet([self.key]).as_dict(private=False)
            return httpx.Response(200, json=keys, request=httpx.Request("GET", url))

        monkeypatch.setattr(adapter.httpx, "get", get)

    def fetch(self, _url, code, code_verifier):
        self.verifiers.append(code_verifier)
        now = int(real_time.time())
        claims = {
            "iss": "https://accounts.google.com",
            "aud": "test-client",
            "iat": now,
            "exp": now + 300,
            "nonce": self.nonce,
            **self.account,
            **self.changes,
        }
        return {"id_token": jwt.encode({"alg": "RS256", "kid": "one"}, claims, self.signing_key)}

    def visit(self, app, url: str) -> str:
        """The person approves at Google and is sent back to the shared address."""
        query = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
        assert query["redirect_uri"] == "http://auth.erp.test/api/v1/auth/google/callback"
        assert query["code_challenge_method"] == "S256"
        self.nonce = query["nonce"]
        self.challenges.append(query["code_challenge"])
        return self.callback(app, query["state"])

    def callback(self, app, state: str, **extra) -> str:
        with TestClient(app, base_url="http://auth.erp.test", follow_redirects=False) as client:
            answer = client.get(
                "/api/v1/auth/google/callback", params={"state": state, "code": "c", **extra}
            )
        return answer.headers.get("location", str(answer.status_code))


@pytest.fixture
def fake(monkeypatch):
    return FakeGoogle(monkeypatch)


def journey(app, fake, browser, purpose, token=None):
    body = {"purpose": purpose, **({"invitation_token": token} if token else {})}
    started = browser.post("/auth/google/start", json=body)
    if started.status_code != 200:
        return started
    location = fake.visit(app, started.json()["authorization_url"])
    assert location.startswith(f"http://{browser.host}/google#")
    if "code=" not in location:
        return location
    return browser.post("/auth/google/complete", json={"code": location.split("code=")[1]})


def test_link_then_sign_in(app, world, fake):
    org = world.org()
    person = org.person("teacher", 0)
    refused = journey(app, fake, org.browser(), "sign_in")
    assert refused.json()["code"] == "google_failed"

    org.stale(person)
    stale = person.browser.post("/auth/google/start", json={"purpose": "link"})
    assert stale.json()["code"] == "reauthentication_required"
    person.browser.post("/me/reauthenticate", json={"password": PASSWORD})
    assert journey(app, fake, person.browser, "link").status_code == 200
    assert person.browser.get("/me").json()["google_linked"]

    # Google may change the address. The link follows the account, not the address.
    fake.account["email"] = "renamed@example.com"
    browser = org.browser()
    assert journey(app, fake, browser, "sign_in").json()["stage"] == "full"
    assert browser.get("/me").json()["id"] == str(person.id)
    assert org.events("google.linked")


def test_a_matching_email_is_not_enough(app, world, fake):
    org = world.org()
    person = org.person("teacher", 0)
    fake.account["email"] = person.email
    browser = org.browser()
    assert journey(app, fake, browser, "sign_in").status_code == 401
    assert browser.get("/me").status_code == 401
    assert not person.browser.get("/me").json()["google_linked"]
    assert org.events("session.sign_in")[-1].new_values["reason"] == "not linked"


def test_google_does_not_replace_mfa(app, world, fake):
    org = world.org()
    admin = org.person("organization_administrator")
    journey(app, fake, admin.browser, "link")
    browser = org.browser()
    assert journey(app, fake, browser, "sign_in").json()["stage"] == "mfa_required"
    assert browser.get("/users").status_code == 403
    assert browser.post("/auth/mfa/verify", json={"code": code()}).json()["stage"] == "full"


def test_approved_domains(app, world, fake):
    org = world.org()
    owner = org.person("organization_administrator")
    person = org.person("teacher", 0)
    journey(app, fake, person.browser, "link")
    owner.browser.patch("/organization", json={"google_domains": ["school.example"]})
    # The address text matches, but Google does not vouch for the domain.
    fake.account["email"] = "x@school.example"
    assert journey(app, fake, org.browser(), "sign_in").status_code == 401
    fake.account["hd"] = "other.example"
    assert journey(app, fake, org.browser(), "sign_in").status_code == 401
    fake.account["hd"] = "school.example"
    assert journey(app, fake, org.browser(), "sign_in").status_code == 200
    owner.browser.patch("/organization", json={"google_enabled": False})
    off = org.browser().post("/auth/google/start", json={"purpose": "sign_in"})
    assert off.json()["code"] == "google_unavailable"
    assert org.browser().get("/auth/context").json()["google_enabled"] is False


def test_invitation_with_google_then_unlink(app, world, fake):
    org = world.org()
    owner = org.person("organization_administrator")
    address = f"{world.slug()}@example.com"
    body = {
        "full_name": "New",
        "username": "google.person",
        "email": address,
        "assignments": [org.scope_json(org.role("teacher"), 0)],
    }
    owner.browser.post("/users", json=body)
    world.work()
    token = world.mailbox.last("invitation", address).token
    browser = org.browser()
    assert journey(app, fake, browser, "accept_invitation", token).json()["stage"] == "full"
    assert browser.get("/me").json()["has_password"] is False
    assert browser.delete("/me/google").json()["code"] == "current_method_required"
    assert browser.put("/me/password", json={"new_password": NEW_PASSWORD}).status_code == 200
    assert browser.delete("/me/google").status_code == 204
    assert journey(app, fake, org.browser(), "sign_in").status_code == 401


def test_confirming_identity_with_google(app, world, fake):
    org = world.org()
    person = org.person("teacher", 0)
    journey(app, fake, person.browser, "link")
    org.stale(person)
    fake.account["sub"] = "someone-else"
    assert journey(app, fake, person.browser, "reauthenticate").status_code == 401
    fake.account["sub"] = "g-1"
    assert journey(app, fake, person.browser, "reauthenticate").status_code == 200
    assert (
        person.browser.put("/me/password", json={"new_password": NEW_PASSWORD}).status_code == 200
    )


def test_one_google_account_at_two_customers(app, world, fake):
    a, b = world.org(), world.org()
    in_a, in_b = a.person("teacher", 0), b.person("teacher", 0)
    for person in (in_a, in_b):
        assert journey(app, fake, person.browser, "link").status_code == 200
    for org, person in ((a, in_a), (b, in_b)):
        browser = org.browser()
        journey(app, fake, browser, "sign_in")
        assert browser.get("/me").json()["id"] == str(person.id)
    colleague = a.person("teacher", 0)
    clash = journey(app, fake, colleague.browser, "link")
    assert clash.json()["code"] == "google_already_linked"


def test_password_sign_in_works_when_google_does_not(app, world, fake, monkeypatch):
    org = world.org()
    person = org.person("teacher", 0)

    def down(*_args, **_kwargs):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(adapter.OAuth2Client, "fetch_token", down)
    assert journey(app, fake, org.browser(), "sign_in").endswith("#error=failed")
    body = {"identifier": person.username, "password": PASSWORD}
    assert org.browser().post("/auth/sign-in", json=body).status_code == 200
