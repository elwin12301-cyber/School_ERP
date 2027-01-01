"""Story 5: corrections after publishing (FR-020 to FR-022, R9)."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from tests.exam_api import Exams


@pytest.fixture
def admin(world):
    org = world.org()
    person = Exams(org, org.person("school_administrator", 0))
    person.ready_for_exams("Anu A", "Bala B", "Chitra C")
    person.fill_half()
    return person


@pytest.fixture
def principal(admin):
    person = admin.as_person(admin.org.person("principal", 0))
    person.publish()
    return person


def theory(card, subject="Maths"):
    row = next(s for s in card["content"]["subjects"] if s["name"] == subject)
    return row["exams"][0]["parts"][0]["part_id"]


def mark(card, value, subject="Maths"):
    return {"kind": "mark", "part_id": theory(card, subject), "state": "mark", "value": value * 100}


def test_asked_by_a_teacher_and_approved_by_the_principal(admin, principal):
    card = principal.cards()["Anu A"]
    maths = admin.teacher("Maths")
    asked = maths.correct(card, **mark(card, 70))
    assert (asked["old"], asked["new"], asked["status"]) == ("60", "70", "waiting")
    assert asked["what"] == "Half-yearly: Theory" and asked["cards"] == 1
    assert principal.cards()["Anu A"]["open_correction"]
    assert principal.cards()["Anu A"]["content"]["percent"] == 79
    assert principal.decide(asked)["status"] == "approved"
    new = principal.cards()["Anu A"]
    assert new["revision"] == 2 and new["content"]["percent"] == 84  # 167 of 200 is 83.5
    old = principal.get(f"/report-cards/{card['id']}")
    assert old["content"]["percent"] == 79 and not old["latest"]
    assert len(principal.get(f"/students/{admin.id('Anu A')}/report-cards")) == 2
    changes = maths.get(f"{maths.url()}/changes")
    assert changes[0]["action"] == "corrected" and changes[0]["new"] == "70"
    names = {e.action for e in admin.org.events()}
    assert {"result.correction_asked", "result.correction_approved"} <= names


def test_nobody_approves_their_own_request(admin, principal):
    card = principal.cards()["Anu A"]
    asked = principal.correct(card, **mark(card, 70))
    assert not asked["may_decide"]
    assert principal.decide(asked, status=403)["code"] == "own_request"
    admin.decide(asked, status=403)
    assert principal.cards()["Anu A"]["revision"] == 1


def test_a_refusal_needs_a_reason(admin, principal):
    card = principal.cards()["Anu A"]
    asked = admin.correct(card, **mark(card, 70))
    assert principal.decide(asked, approve=False, status=422)["code"] == "reason_required"
    done = principal.decide(asked, approve=False, note="The paper says 60")
    assert done["status"] == "refused" and done["note"] == "The paper says 60"
    assert principal.decide(done, status=409)["code"] == "already_decided"
    assert principal.cards()["Anu A"]["revision"] == 1


def test_only_what_can_be_corrected(admin, principal):
    card = principal.cards()["Anu A"]
    assert admin.correct(card, 422, **mark(card, 60))["fields"] == {"value": "same"}
    assert admin.correct(card, 422, **mark(card, 81))["fields"] == {"value": "above_maximum"}
    absent = {"kind": "mark", "part_id": theory(card), "state": "absent", "value": 5}
    assert admin.correct(card, 422, **absent)["fields"] == {"value": "required"}
    unknown = {**mark(card, 50), "part_id": admin.area["id"]}
    assert admin.correct(card, 422, **unknown)["fields"] == {"part_id": "unknown"}
    maths = admin.teacher("Maths")
    maths.correct(card, 404, **mark(card, 50, "Science"))
    maths.correct(card, 404, kind="remark", remark="Good")
    accountant = admin.as_person(admin.org.person("accountant", 0))
    accountant.correct(card, 403, **mark(card, 50))


def test_one_open_request_for_each_mark(admin, principal):
    card = principal.cards()["Anu A"]
    first = admin.correct(card, **mark(card, 70))
    assert admin.correct(card, 409, **mark(card, 71))["code"] == "correction_waiting"
    admin.correct(card, **mark(card, 70, "Science"))
    url = f"/result-corrections/{first['id']}/withdraw"
    principal.call("POST", url, None, 404)
    assert admin.call("POST", url)["status"] == "withdrawn"
    second = admin.correct(card, **mark(card, 71))
    listed = admin.get(f"/schools/{admin.school_id}/result-corrections?status=waiting")["items"]
    assert len(listed) == 2 and second["id"] in [x["id"] for x in listed]


def test_ten_approvals_at_the_same_moment(admin, principal):
    card = principal.cards()["Anu A"]
    asked = admin.correct(card, **mark(card, 70))
    url = f"/result-corrections/{asked['id']}/decision"
    body = {"version": 1, "approve": True}
    with ThreadPoolExecutor(10) as pool:
        found = list(
            pool.map(lambda _: principal.browser.post(url, json=body).status_code, range(10))
        )
    assert found.count(200) == 1 and found.count(409) == 9
    assert principal.cards()["Anu A"]["revision"] == 2


def test_every_card_with_the_mark_is_issued_again(admin, principal):
    admin.fill_annual()
    principal.publish(admin.year_, "year")
    half, whole = principal.cards()["Anu A"], principal.cards(admin.year_, "year")["Anu A"]
    asked = admin.correct(half, **mark(half, 80))
    assert asked["cards"] == 2
    principal.decide(asked)
    after = principal.cards(admin.year_, "year")["Anu A"]
    assert (whole["revision"], after["revision"]) == (1, 2)
    # Maths 95 and 92: 93.2. Science 74.8.
    assert after["content"]["percent"] == 84 and after["content"]["passed"]
    assert principal.cards()["Anu A"]["content"]["percent"] == 89  # 177 of 200
    bala = principal.cards(admin.year_, "year")["Bala B"]
    assert bala["revision"] == 1


def test_correcting_an_older_issue_is_refused(admin, principal):
    card = principal.cards()["Anu A"]
    principal.decide(admin.correct(card, **mark(card, 70)))
    assert admin.correct(card, 409, **mark(card, 75))["code"] == "changed"
    new = principal.cards()["Anu A"]
    principal.decide(admin.correct(new, **mark(new, 75)))
    assert principal.cards()["Anu A"]["revision"] == 3


def test_absent_becomes_a_mark(admin, principal):
    card = principal.cards()["Bala B"]
    asked = admin.correct(card, **mark(card, 90, "Science"))
    principal.decide(asked)
    content = principal.cards()["Bala B"]["content"]
    assert content["percent"] == 64 and content["passed"] is False  # Maths is still not passed
