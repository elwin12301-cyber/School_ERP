"""Story 1: a school opens admissions."""

from datetime import timedelta

from erp.core import clock

NOTICE = "We use what you enter here only to decide on this application for a place."


def start(world, *, enabled=True):
    org = world.org()
    setup = org.academics()
    owner = org.person("organization_administrator")
    base = f"/admissions/schools/{setup.school_id}"
    if enabled:
        answer = owner.browser.patch(f"{base}/settings", json={"version": 0, "enabled": True})
        assert answer.status_code == 200, answer.text
    return org, setup, owner.browser, base


def new_round(browser, setup, base, name="2027 entry"):
    today = clock.now().date()
    body = {
        "campus_id": str(setup.campus_id),
        "year_id": str(setup.year_id),
        "name": name,
        "opens_on": str(today - timedelta(days=2)),
        "closes_on": str(today + timedelta(days=30)),
    }
    answer = browser.post(f"{base}/rounds", json=body)
    assert answer.status_code == 201, answer.text
    return answer.json()


def add_class(browser, setup, round_id, **values):
    body = {"version": 0, "class_id": str(setup.class_id), "seats": 2, "young": False, **values}
    return browser.put(f"/admission-rounds/{round_id}/classes", json=body)


def test_admissions_is_off_until_the_school_turns_it_on(world):
    org, _, browser, base = start(world, enabled=False)
    assert browser.get(f"{base}/settings").json()["enabled"] is False
    for address in (f"{base}/rounds", f"{base}/notice"):
        assert browser.get(address).status_code == 404
    teacher = org.person("teacher", 0)
    assert teacher.browser.get(f"{base}/settings").status_code == 403


def test_a_round_needs_classes_and_a_notice_before_it_opens(world):
    _, setup, browser, base = start(world)
    round_ = new_round(browser, setup, base)
    assert round_["status"] == "draft" and round_["classes"] == []
    address = f"/admission-rounds/{round_['id']}"
    opening = {"version": 1, "status": "open"}
    assert browser.patch(address, json=opening).json()["code"] == "notice_missing"
    written = browser.put(f"{base}/notice", json={"number": 0, "text": NOTICE})
    assert written.json()["number"] == 1, written.text
    again = browser.put(f"{base}/notice", json={"number": 0, "text": NOTICE})
    assert again.json()["code"] == "changed"
    assert browser.patch(address, json=opening).json()["fields"] == {"status": "no_classes"}
    added = add_class(browser, setup, round_["id"])
    assert added.status_code == 200, added.text
    assert browser.patch(address, json=opening).json()["status"] == "open"
    back = browser.patch(address, json={"version": 2, "status": "draft"})
    assert back.json()["code"] == "status_conflict"
    assert browser.get(f"{base}/rounds").json()[0]["classes"][0]["seats"] == 2


def test_classes_one_to_eight_have_no_test_or_interview(world):
    _, setup, browser, base = start(world)
    round_ = new_round(browser, setup, base)
    refused = add_class(browser, setup, round_["id"], young=True, steps_on=True)
    assert refused.json()["code"] == "screening_forbidden"
    assert add_class(browser, setup, round_["id"], young=True).json()["steps_on"] is False


def test_what_a_class_asks_is_checked_and_kept_in_the_history(world):
    org, setup, browser, base = start(world)
    round_ = new_round(browser, setup, base)
    for values, field in (
        ({"min_age_months": 60}, "reference_date"),
        (
            {"min_age_months": 80, "max_age_months": 60, "reference_date": str(setup.first)},
            "max_age_months",
        ),
        ({"admission_fee": 100}, "admission_fee_name"),
        ({"application_fee_required": True}, "application_fee"),
    ):
        answer = add_class(browser, setup, round_["id"], **values)
        assert list(answer.json()["fields"]) == [field], answer.text
    added = add_class(browser, setup, round_["id"], documents=["birth_certificate"]).json()
    changed = add_class(browser, setup, round_["id"], version=added["version"], seats=5)
    assert changed.json()["seats"] == 5 and changed.json()["documents"] == []
    stale = add_class(browser, setup, round_["id"], version=added["version"], seats=9)
    assert stale.json()["code"] == "changed"
    assert len(org.events("admission_class.updated")) == 1


def test_a_round_with_applications_is_closed_but_not_deleted(world):
    org = world.org()
    child = org.admissions(org.student(org.academics()))
    browser = org.person("organization_administrator").browser
    address = f"/admission-rounds/{child.ids['round_id']}"
    assert browser.delete(address).json()["code"] == "in_use"
    removing = browser.delete(f"/admission-classes/{child.ids['senior_class_id']}")
    assert removing.json()["code"] == "in_use"
    assert browser.patch(address, json={"version": 1, "status": "closed"}).status_code == 200


def test_an_unused_round_is_deleted(world):
    _, setup, browser, base = start(world)
    round_ = new_round(browser, setup, base)
    add_class(browser, setup, round_["id"])
    assert browser.delete(f"/admission-rounds/{round_['id']}").status_code == 204
    assert browser.get(f"{base}/rounds").json() == []


def test_a_campus_sees_only_its_own_rounds(world):
    org, setup, browser, base = start(world)
    new_round(browser, setup, base)
    own = org.person("school_administrator", 0)
    assert len(own.browser.get(f"{base}/rounds").json()) == 1
    elsewhere = org.person("school_administrator", 1)
    assert elsewhere.browser.get(f"{base}/rounds").status_code == 404
