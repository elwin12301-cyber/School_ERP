"""Story 3: limits on password guessing (FR-015, FR-017)."""

from tests.factories import PASSWORD


def attempt(org, identifier, password="wrong", ip="10.0.0.1"):
    browser = org.browser()
    browser._transport.client = (ip, 50000)
    return browser.post("/auth/sign-in", json={"identifier": identifier, "password": password})


def test_known_and_unknown_users_look_the_same(world):
    org = world.org()
    person = org.person("teacher", 0)
    answers = {}
    for name in (person.username, "nobody.here"):
        answers[name] = [
            (r.status_code, r.json()["code"], r.json()["message"])
            for r in (attempt(org, name) for _ in range(6))
        ]
    assert answers[person.username] == answers["nobody.here"]
    assert [a[1] for a in answers["nobody.here"]] == ["invalid_credentials"] * 5 + [
        "account_blocked"
    ]


def test_a_block_lasts_fifteen_minutes(world, time):
    org = world.org()
    person = org.person("teacher", 0)
    for _ in range(5):
        attempt(org, person.username)
        time.forward(minutes=2)
    assert attempt(org, person.username, PASSWORD).status_code == 429
    # The email address is another name for the same account, so it is blocked too.
    assert attempt(org, person.email, PASSWORD).status_code == 429
    time.forward(minutes=12)
    assert attempt(org, person.username, PASSWORD).status_code == 429
    time.forward(minutes=2)
    assert attempt(org, person.username, PASSWORD).status_code == 200
    world.work()
    assert world.mailbox.count("blocked") == 1
    assert len(org.events("session.blocked")) == 1


def test_a_correct_password_clears_the_count(world):
    org = world.org()
    person = org.person("teacher", 0)
    for _ in range(4):
        attempt(org, person.username)
    assert attempt(org, person.username, PASSWORD).status_code == 200
    for _ in range(4):
        assert attempt(org, person.username).status_code == 401


def test_one_address_trying_many_accounts_is_slowed(world, time):
    org = world.org()
    person = org.person("teacher", 0)
    for n in range(10):
        attempt(org, f"guess{n}")
    assert attempt(org, person.username, PASSWORD).json()["code"] == "too_many_attempts"
    assert attempt(org, person.username, PASSWORD, ip="10.0.0.2").status_code == 200
    # Slowed, not shut out: a whole school may share the address.
    time.forward(seconds=11)
    assert attempt(org, person.username, PASSWORD).status_code == 200


def test_one_person_mistyping_does_not_slow_a_shared_address(world):
    org = world.org()
    clumsy, other = org.person("teacher", 0), org.person("teacher", 0)
    for _ in range(12):
        attempt(org, clumsy.username)
    assert attempt(org, other.username, PASSWORD).status_code == 200


def test_parallel_guesses_cannot_pass_the_limit(world):
    from concurrent.futures import ThreadPoolExecutor

    org = world.org()
    person = org.person("teacher", 0)
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda _: attempt(org, person.username).status_code, range(12)))
    assert results.count(401) == 5 and results.count(429) == 7
