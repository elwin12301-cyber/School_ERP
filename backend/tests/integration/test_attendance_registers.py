"""Stories 1 and 4: marking and correcting a register."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from types import SimpleNamespace

import pytest

from erp.core import clock
from erp.modules.academics.public import today
from erp.modules.attendance import rules
from tests.attendance_api import Attendance
from tests.student_api import day


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def admin(org):
    person = Attendance(org, org.person("school_administrator", 0))
    return person.school("Anu A", "Bala B", "Chitra C")


def test_only_exceptions_need_changing(org, admin):
    teacher = admin.class_teacher()
    (own,) = teacher.get("/me/attendance")
    assert not own["marked"] and own["day"] == "school_day"
    before = teacher.register()
    assert not before["marked"] and before["can"] == "mark" and before["version"] == 0
    assert {(s["status"], s["proposed"]) for s in before["students"]} == {(None, "present")}
    saved = teacher.mark(Bala="absent", Chitra="late")
    assert saved["marked"] and not saved["marked_later"]
    assert teacher.statuses() == {"Anu": "present", "Bala": "absent", "Chitra": "late"}
    assert teacher.get("/me/attendance")[0]["marked"]
    teacher.mark(Bala="present")
    (change,) = teacher.get(teacher.url() + "/changes")
    assert (change["before"], change["after"], change["reason"]) == ("absent", "present", None)
    event = org.events("attendance.marked")[0]
    assert event.new_values["counts"] == "absent 1, late 1, present 1"


def test_everyone_present_also_counts_as_marked(admin):
    assert admin.mark()["marked"]
    assert set(admin.statuses().values()) == {"present"}


def test_who_may_mark(org, admin):
    subject = org.person("teacher", 0)
    (english,) = admin.subjects("English")
    taught = admin.teach(admin.year_, admin.item, english)["subjects"][0]
    admin.assign(admin.a, subject, day(-10), {"id": taught["id"]})
    for person in (subject, org.person("teacher", 0), org.person("accountant", 0)):
        other = admin.as_person(person)
        assert other.browser.get(admin.url()).status_code in (403, 404)
        body = admin.marks()
        assert other.browser.put(admin.url(), json=body).status_code in (403, 404)
    teacher = admin.class_teacher()
    teacher.register()
    end = f"/teacher-assignments/{admin.work_['id']}/end"
    admin.call("POST", end, {"last_day": day(-1)})
    teacher.register(status=404)
    assert admin.as_person(org.person("principal", 0)).register()["can"] == "mark"


def test_sending_the_same_again_is_a_success(org, admin):
    teacher = admin.class_teacher()
    body = teacher.marks(Bala="absent")
    first = teacher.call("PUT", teacher.url(), body)
    again = teacher.call("PUT", teacher.url(), body)  # the first answer never arrived
    assert again["version"] == first["version"] == 1
    assert len(org.events("attendance.marked")) == 1
    assert org.events("attendance.changed") == []


def test_two_people_at_once(admin):
    bodies = [admin.marks(Anu="absent"), admin.marks(Bala="absent")]

    def save(body):
        return admin.browser.put(admin.url(), json=body).status_code

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(save, bodies)) == [200, 409]


def test_what_cannot_be_marked(admin):
    body = admin.marks()
    admin.refused("PUT", admin.url(1), body, 409, "future_date")
    admin.refused("PUT", admin.url(300), body, 409, "not_a_school_day")
    fewer = {**body, "marks": body["marks"][1:]}
    admin.refused("PUT", admin.url(), fewer, 409, "list_changed")
    admin.add("New Child", section_id=admin.a["id"])
    admin.refused("PUT", admin.url(), body, 409, "list_changed")
    timed = admin.marks()
    timed["marks"][0]["arrived_at"] = "09:15"
    admin.call("PUT", admin.url(), timed, 422)
    timed["marks"][0]["status"] = "late"
    assert admin.call("PUT", admin.url(), timed)["students"][0]["arrived_at"] == "09:15"


def test_a_student_added_after_marking_is_not_marked(admin):
    admin.mark()
    admin.add("New Child", section_id=admin.a["id"])
    assert admin.statuses()["New"] is None
    day_ = admin.get(f"/campuses/{admin.campuses[0]}/attendance")["sections"][0]
    assert day_["marked"] and day_["counts"]["not_marked"] == 1
    assert admin.mark()["version"] == 2


def test_after_the_time_limit(org, admin):
    teacher = admin.class_teacher()
    assert teacher.register(-1)["can"] == "nothing"
    teacher.refused("PUT", teacher.url(-1), teacher.marks(-1), 403, "edit_time_over")
    admin.limit(1)
    assert teacher.register(-1)["can"] == "mark"
    teacher.mark(-1, Bala="absent")
    admin.limit(0)
    principal = admin.as_person(org.person("principal", 0))
    assert principal.register(-1)["needs_reason"]
    fixed = principal.marks(-1, Bala="present")
    principal.refused("PUT", principal.url(-1), fixed, 422, "reason_required")
    saved = principal.mark(-1, reason="Was in the library", Bala="present")
    assert [s["corrected"] for s in saved["students"]] == [False, True, False]
    (change,) = principal.get(principal.url(-1) + "/changes")
    assert change["before"] == "absent" and change["reason"] == "Was in the library"
    late = principal.mark(-2, reason="Forgotten")
    assert late["marked_later"]


@pytest.mark.parametrize(("moment", "open_"), [("18:29", True), ("18:30", False)])
def test_the_limit_ends_at_midnight_in_india(monkeypatch, moment, open_):
    """18:30 in UTC is midnight in Kolkata."""
    monkeypatch.setattr(clock, "now", lambda: datetime.fromisoformat(f"2026-06-10T{moment}+00:00"))
    school = SimpleNamespace(organization=SimpleNamespace(time_zone="Asia/Kolkata"))
    assert rules.in_time(date(2026, 6, 10), today(school), 0) is open_


def test_a_closed_year_refuses_everyone(admin):
    admin.mark()
    following = admin.year("Next", day(201), day(500))
    body = {"version": 1, "closes_year_id": admin.year_["id"], "undecided_students": 3}
    url = f"/academic-years/{following['id']}/make-current"
    admin.call("POST", url, body)
    assert admin.register()["can"] == "nothing" and admin.register()["marked"]
    admin.refused("PUT", admin.url(), admin.marks(Anu="absent"), 409, "year_closed")
