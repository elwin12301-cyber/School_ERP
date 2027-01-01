"""Story 6: a guardian asks for leave, staff decide (FR-013, research R15)."""

import secrets

import pytest

from tests.attendance_api import Attendance, day
from tests.portal_api import Portal


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def admin(org):
    found = Attendance(org, org.person("school_administrator", 0))
    return found.school("Anu A", "Bala B")


@pytest.fixture
def office(admin):
    found = Portal(admin.org, admin.person)
    found.notice()
    return found


@pytest.fixture
def family(admin, office):
    return office.family(admin.kids["Anu A"])


@pytest.fixture
def teacher(admin):
    return admin.class_teacher()


def ask(family, child, first=1, last=2, status=201, key=None, **extra):
    body = {"first_day": day(first), "last_day": day(last), "kind": "family", **extra}
    headers = {"Idempotency-Key": key or secrets.token_hex(8)}
    url = f"/family/children/{child['id']}/leave-requests"
    answer = family.browser.post(url, json=body, headers=headers)
    assert answer.status_code == status, answer.text
    return answer.json()


def waiting(person, status="waiting"):
    url = f"/campuses/{person.campuses[0]}/leave-requests?status={status}"
    return person.get(url)["items"]


def decide(person, row, accept=True, status=200, **extra):
    body = {"version": row["version"], "accept": accept, **extra}
    return person.call("POST", f"/leave-requests/{row['id']}/decision", body, status)


def test_asked_and_accepted(org, admin, teacher, family):
    anu = admin.kids["Anu A"]
    asked = ask(family, anu, -1, 1, note="A wedding")
    assert asked["status"] == "waiting" and asked["asked_by_me"]
    assert family.child(anu)["leave_waiting"] == 1
    admin.limit(5)
    teacher.mark(-1, Anu="absent")
    (row,) = waiting(teacher)
    assert (row["full_name"], row["asked_by"], row["note"]) == ("Anu A", "Meena Kumar", "A wedding")
    assert row["class_name"] == "Class 8" and row["may_decide"]
    done = decide(teacher, row, answer="Enjoy the day")
    assert done["status"] == "accepted" and not done["may_decide"]
    assert teacher.statuses(-1)["Anu"] == "leave"
    (leave,) = admin.get(f"/students/{anu['id']}/leaves")
    assert leave["asked_by"] == "Meena Kumar" and leave["first_day"] == day(-1)
    (shown,) = family.child(anu, "/leave-requests")
    assert shown["status"] == "accepted" and shown["answer"] == "Enjoy the day"
    decide(teacher, done, status=409)
    ask(family, anu, 1, 1, status=409)  # already on leave
    for action in ("leave_request.created", "leave_request.accepted", "leave.recorded"):
        assert len(org.events(action)) == 1


def test_refused_with_a_reason(admin, teacher, family):
    anu = admin.kids["Anu A"]
    ask(family, anu)
    (row,) = waiting(teacher)
    assert decide(teacher, row, False, 422)["fields"] == {"answer": "required"}
    decide(teacher, row, False, answer="There is an exam")
    (shown,) = family.child(anu, "/leave-requests")
    assert shown["status"] == "refused" and shown["answer"] == "There is an exam"
    assert admin.get(f"/students/{anu['id']}/leaves") == []
    ask(family, anu)  # may ask again


def test_withdrawn_before_an_answer(admin, teacher, family):
    anu = admin.kids["Anu A"]
    asked = ask(family, anu)
    url = f"/family/children/{anu['id']}/leave-requests/{asked['id']}/withdraw"
    (row,) = waiting(teacher)
    assert family.call("POST", url)["status"] == "withdrawn"
    decide(teacher, row, status=409)
    family.call("POST", url, status=409)
    assert waiting(teacher) == []


def test_impossible_days(admin, family):
    anu = admin.kids["Anu A"]
    for first, last, field, why in (
        (2, 1, "last_day", "before_first"),
        (-8, 1, "first_day", "too_early"),
        (5, 400, "last_day", "too_late"),
    ):
        assert ask(family, anu, first, last, 422)["fields"] == {field: why}
    ask(family, anu, -7, 1)
    assert ask(family, anu, 1, 3, 409)["code"] == "leave_overlaps"


def test_sent_twice_is_one_request(admin, family):
    anu = admin.kids["Anu A"]
    one, two = (ask(family, anu, key="same-key-1") for _ in range(2))
    assert one["id"] == two["id"] and len(family.child(anu, "/leave-requests")) == 1


def test_parents_do_not_see_notes_of_each_other(admin, office, family):
    anu = admin.kids["Anu A"]
    father = {"relationship": "father", "guardian": {"full_name": "Ravi K", "phone": "9876543210"}}
    office.call("POST", f"/students/{anu['id']}/guardians", father, 201)
    other = office.family(anu, name="Ravi K")
    asked = ask(family, anu, note="Private reason")
    (shown,) = other.child(anu, "/leave-requests")
    assert shown["note"] is None and not shown["asked_by_me"]
    url = f"/family/children/{anu['id']}/leave-requests/{asked['id']}/withdraw"
    other.call("POST", url, status=404)


def test_who_sees_and_decides(org, admin, teacher, family):
    ask(family, admin.kids["Anu A"])
    (row,) = waiting(admin)
    other = admin.as_person(org.person("teacher", 0))
    assert waiting(other) == []
    decide(other, row, status=404)
    accountant = admin.as_person(org.person("accountant", 0))
    decide(accountant, row, status=403)
    url = f"/campuses/{org.schools[1].campuses[0]}/leave-requests"
    admin.get(url, 404)


def test_late_days_need_a_correction(admin, teacher, family):
    """Accepting follows the time limit of the register, as when leave is asked for on paper."""
    teacher.mark(0, Anu="absent")
    admin.limit(5)
    teacher.mark(-3, Anu="absent")
    admin.limit(0)
    ask(family, admin.kids["Anu A"], -3, -3)
    (row,) = waiting(teacher)
    assert decide(teacher, row, status=403)["code"] == "edit_time_over"
    (row,) = waiting(admin)
    decide(admin, row, status=422)
    decide(admin, row, reason="Told us on time")
    assert teacher.statuses(-3)["Anu"] == "leave"
