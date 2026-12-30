"""Story 5: tampering with the Google journey (FR-018)."""

import base64
import hashlib
from urllib.parse import parse_qs, urlparse

import pytest
from joserfc.jwk import RSAKey

from tests.integration.test_google import FakeGoogle, journey


@pytest.fixture
def fake(monkeypatch):
    return FakeGoogle(monkeypatch)


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def linked(app, org, fake):
    person = org.person("teacher", 0)
    assert journey(app, fake, person.browser, "link").status_code == 200
    return person


def begin(app, fake, browser):
    url = browser.post("/auth/google/start", json={"purpose": "sign_in"}).json()[
        "authorization_url"
    ]
    return url, parse_qs(urlparse(url).query)["state"][0]


@pytest.mark.parametrize(
    "changes",
    [
        {"nonce": "different"},
        {"aud": "another-client"},
        {"iss": "https://evil.example"},
        {"exp": 1000},
        {"email_verified": False},
        {"email_verified": "true"},
    ],
)
def test_wrong_claims(app, org, linked, fake, changes):
    fake.changes = changes
    browser = org.browser()
    answer = journey(app, fake, browser, "sign_in")
    assert isinstance(answer, str) or answer.status_code == 401
    assert browser.get("/me").status_code == 401


def test_wrong_signature(app, org, linked, fake):
    fake.signing_key = RSAKey.generate_key(2048, {"kid": "one"})
    assert journey(app, fake, org.browser(), "sign_in").endswith("#error=failed")


def test_altered_or_repeated_state(app, world, org, linked, fake):
    browser = org.browser()
    url, state = begin(app, fake, browser)
    other = world.org()
    swapped = f"{other.id.hex}.{state.split('.')[1]}"
    for bad in ("", "junk", state + "x", swapped):
        assert fake.callback(app, bad) == "400", bad
    assert "#code=" in fake.visit(app, url)
    assert fake.callback(app, state) == "400"


def test_handoff_is_single_use_short_and_bound_to_the_browser(app, world, org, linked, fake, time):
    browser = org.browser()
    url, _ = begin(app, fake, browser)
    handoff = fake.visit(app, url).split("code=")[1]
    # A victim who opens the attacker's link must not be signed in to the attacker's account.
    assert org.browser().post("/auth/google/complete", json={"code": handoff}).status_code == 400
    assert (
        world.org().browser().post("/auth/google/complete", json={"code": handoff}).status_code
        == 400
    )
    assert browser.post("/auth/google/complete", json={"code": handoff}).status_code == 200
    assert browser.post("/auth/google/complete", json={"code": handoff}).status_code == 400

    late = org.browser()
    url, _ = begin(app, fake, late)
    handoff = fake.visit(app, url).split("code=")[1]
    time.forward(seconds=61)
    assert late.post("/auth/google/complete", json={"code": handoff}).status_code == 400


def test_pkce_verifier_matches_its_challenge(app, org, linked, fake):
    digest = hashlib.sha256(fake.verifiers[-1].encode()).digest()
    assert base64.urlsafe_b64encode(digest).rstrip(b"=").decode() == fake.challenges[-1]


def test_cancelling(app, org, fake):
    browser = org.browser()
    _, state = begin(app, fake, browser)
    location = fake.callback(app, state, error="access_denied")
    assert location == f"http://{org.slug}.erp.test/google#error=cancelled"


def test_linking_needs_the_same_session(app, org, fake):
    a, b = org.person("teacher", 0), org.person("teacher", 0)
    url = a.browser.post("/auth/google/start", json={"purpose": "link"}).json()["authorization_url"]
    handoff = fake.visit(app, url).split("code=")[1]
    b.browser.cookies.set("google_flow", a.browser.cookies["google_flow"])
    assert b.browser.post("/auth/google/complete", json={"code": handoff}).status_code == 400
    assert not b.browser.get("/me").json()["google_linked"]
