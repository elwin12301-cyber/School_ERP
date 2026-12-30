"""Story 6: sessions and new-device notices (FR-022, FR-023)."""

from tests.factories import PASSWORD


def sign_in(org, person, browser=None):
    browser = browser or org.browser()
    body = {"identifier": person.username, "password": PASSWORD}
    assert browser.post("/auth/sign-in", json=body).status_code == 200
    return browser


def test_listing_and_ending_one_session(world):
    org = world.org()
    person = org.person("teacher", 0)
    phone = sign_in(org, person)
    rows = person.browser.get("/me/sessions").json()
    assert len(rows) == 2 and [r["current"] for r in rows].count(True) == 1
    other = next(r["id"] for r in rows if not r["current"])
    assert person.browser.delete(f"/me/sessions/{other}").status_code == 204
    assert phone.get("/me").status_code == 401
    assert person.browser.get("/me").status_code == 200


def test_nobody_can_end_a_colleagues_session(world):
    org = world.org()
    a, b = org.person("teacher", 0), org.person("teacher", 0)
    theirs = b.browser.get("/me/sessions").json()[0]["id"]
    assert a.browser.delete(f"/me/sessions/{theirs}").status_code == 404
    assert b.browser.get("/me").status_code == 200


def test_signing_out_everywhere(world):
    org = world.org()
    person = org.person("teacher", 0)
    phone = sign_in(org, person)
    assert phone.delete("/me/sessions").status_code == 204
    assert phone.get("/me").status_code == 401 and person.browser.get("/me").status_code == 401


def test_sign_out(world):
    org = world.org()
    person = org.person("teacher", 0)
    assert person.browser.post("/auth/sign-out").status_code == 204
    person.browser.cookies.set("session", person.token)
    assert person.browser.get("/me").status_code == 401


def test_idle_and_total_limits(world, time):
    org = world.org()
    idle, busy = org.person("teacher", 0), org.person("teacher", 0)
    for _ in range(14):
        time.forward(minutes=50)
        assert busy.browser.get("/me").status_code == 200
    assert idle.browser.get("/me").status_code == 401
    time.forward(minutes=30)
    assert busy.browser.get("/me").status_code == 401  # 12 hours in total


def test_stricter_limits_apply_to_existing_sessions(world, time):
    org = world.org()
    owner, person = org.person("organization_administrator"), org.person("teacher", 0)
    time.forward(minutes=10)
    assert owner.browser.patch("/organization", json={"idle_minutes": 5}).status_code == 200
    assert person.browser.get("/me").status_code == 401


def test_new_devices_are_reported_once(world):
    org = world.org()
    person = org.person("teacher", 0)
    first = sign_in(org, person)
    world.work()
    assert world.mailbox.count("new_device") == 0
    first.post("/auth/sign-out")
    sign_in(org, person, first)
    world.work()
    assert world.mailbox.count("new_device") == 0
    sign_in(org, person)
    world.work()
    assert world.mailbox.last("new_device").values["device"] == "Firefox on Windows"
    assert world.mailbox.count("new_device") == 1


def test_recent_sign_ins(world):
    org = world.org()
    person = org.person("teacher", 0)
    wrong = {"identifier": person.username, "password": "wrong"}
    org.browser().post("/auth/sign-in", json=wrong)
    browser = sign_in(org, person)
    items = browser.get("/me/sign-ins").json()["items"]
    assert [i["succeeded"] for i in items] == [True, False]
