"""Story 2: one person with accounts at two customers (FR-012)."""

from tests.factories import NEW_PASSWORD, PASSWORD


def test_accounts_with_one_email_are_separate(world):
    a, b = world.org(), world.org()
    address = f"{world.slug()}@example.com"
    in_a = a.person("teacher", 0, email=address)
    in_b = b.person("teacher", 0, email=address)
    admin = a.person("organization_administrator")

    a.browser().post("/auth/password/forgot", json={"identifier": address})
    world.work()
    message = world.mailbox.last("password_reset", address)
    assert message.slug == a.slug and world.mailbox.count("password_reset") == 1
    body = {"token": message.token, "new_password": NEW_PASSWORD}
    assert a.browser().post("/auth/password/reset", json=body).status_code == 204

    # B's password and sessions are untouched.
    assert in_b.browser.get("/me").status_code == 200
    old = {"identifier": address, "password": PASSWORD}
    assert b.browser().post("/auth/sign-in", json=old).status_code == 200
    assert a.browser().post("/auth/sign-in", json=old).status_code == 401

    assert admin.browser.post(f"/users/{in_a.id}/deactivate").status_code == 200
    assert in_b.browser.get("/me").status_code == 200
    everything = admin.browser.get("/users").text + admin.browser.get("/audit-events").text
    assert str(in_b.id) not in everything and b.slug not in everything


def test_failed_attempts_in_one_do_not_block_the_other(world):
    a, b = world.org(), world.org()
    address = f"{world.slug()}@example.com"
    a.person("teacher", 0, email=address)
    b.person("teacher", 0, email=address)
    wrong = {"identifier": address, "password": "wrong"}
    for _ in range(6):
        last = a.browser().post("/auth/sign-in", json=wrong)
    assert last.json()["code"] == "account_blocked"
    right = {"identifier": address, "password": PASSWORD}
    assert b.browser().post("/auth/sign-in", json=right).status_code == 200
