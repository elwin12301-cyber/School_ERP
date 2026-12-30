"""Story 1: making a year current, closing and going back (FR-004, FR-005, R2)."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from tests.academic_api import Setup


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def owner(org):
    return Setup(org, org.person("organization_administrator"))


@pytest.fixture
def two(owner):
    return owner.year(), owner.year("2027-28", "2027-06-01", "2028-03-31")


def statuses(setup):
    return {y["name"]: y["status"] for y in setup.years()}


def test_making_a_year_current_closes_the_earlier_one(org, owner, two):
    first, second = two
    assert owner.make_current(first)["status"] == "current"
    # The person must have been told which year closes.
    refused = owner.make_current(second, None, 409)
    assert refused["code"] == "changed"
    assert owner.make_current(second, second["id"], 409)["code"] == "changed"
    assert statuses(owner) == {"2026-27": "current", "2027-28": "planned"}
    owner.make_current(second, first["id"])
    assert statuses(owner) == {"2026-27": "closed", "2027-28": "current"}
    assert len(org.events("academic_year.made_current")) == 2
    assert org.events("academic_year.closed")[0].target_id.hex == first["id"].replace("-", "")


def test_going_back_after_a_mistake(org, owner, two):
    first, second = two
    owner.make_current(first)
    owner.make_current(second, first["id"])
    url = f"/academic-years/{first['id']}"
    closed = owner.get(url)
    assert owner.make_current(closed, second["id"], 409)["code"] == "status_conflict"
    reopened = owner.call("POST", f"{url}/reopen", {"reason": "Wrong year chosen"})
    assert reopened["status"] == "reopened"
    owner.make_current(reopened, second["id"])
    assert statuses(owner) == {"2026-27": "current", "2027-28": "closed"}
    assert org.events("academic_year.reopened")[0].new_values["reason"] == "Wrong year chosen"


def test_only_organization_administrators_reopen(org, owner, two):
    first, second = two
    owner.make_current(first)
    owner.make_current(second, first["id"])
    url = f"/academic-years/{first['id']}"
    reason = {"reason": "Correction"}
    school = Setup(org, org.person("school_administrator", 0))
    school.call("POST", f"{url}/reopen", reason, 403)
    held_at_school = org.custom_role("academic.view", "academic.reopen")
    Setup(org, org.person(held_at_school, 0)).call("POST", f"{url}/reopen", reason, 403)
    owner.call("POST", f"{url}/reopen", {"reason": " "}, 422)
    owner.call("POST", f"{url}/reopen", reason)
    owner.refused("POST", f"{url}/reopen", reason, 409, "status_conflict")
    school.call("POST", f"{url}/close", None, 403)
    assert owner.call("POST", f"{url}/close")["status"] == "closed"
    owner.refused("POST", f"{url}/close", None, 409, "status_conflict")


def test_an_old_copy_cannot_make_a_year_current(owner, two):
    first, _ = two
    owner.call("PATCH", f"/academic-years/{first['id']}", {"version": 1, "name": "New"})
    assert owner.make_current(first, None, 409)["code"] == "changed"


def test_two_people_make_different_years_current_at_once(org, owner, two):
    people = [owner, Setup(org, org.person("organization_administrator"))]

    def attempt(pair):
        setup, year = pair
        url = f"/academic-years/{year['id']}/make-current"
        body = {"version": 1, "closes_year_id": None}
        return setup.browser.post(url, json=body).status_code

    with ThreadPoolExecutor(2) as pool:
        results = sorted(pool.map(attempt, zip(people, two, strict=True)))
    assert results == [200, 409]
    assert sorted(statuses(owner).values()) == ["current", "planned"]
