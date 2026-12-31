"""Story 2: weekly days off, holidays and working days."""

import pytest

from tests.attendance_api import Attendance
from tests.student_api import day


@pytest.fixture
def admin(world):
    org = world.org()
    return Attendance(org, org.person("school_administrator", 0)).school("Anu A")


def weekday(offset=0):
    from datetime import date

    return date.fromisoformat(day(offset)).isoweekday()


def test_days_off_cannot_be_marked_and_keep_their_marks(admin):
    admin.mark(Anu="absent")
    assert admin.total("Anu A") == (0, 1, 0)
    url = admin.days_url("weekly-days-off")
    body = {"version": 0, "weekly_off": [{"weekday": weekday(), "weeks": []}]}
    assert admin.refused("PUT", url, body, 409, "registers_affected") == {"registers": "1"}
    saved = admin.call("PUT", url, {**body, "affected_registers": 1})
    assert saved["version"] == 1 and saved["weekly_off"][0]["weekday"] == weekday()
    found = admin.register()
    assert found["day"] == "weekly_off" and found["can"] == "nothing" and found["marked"]
    assert admin.statuses() == {"Anu": "absent"} and admin.total("Anu A") == (0, 0, None)
    work = {"kind": "working_day", "name": "Sports", "starts_on": day(), "ends_on": day()}
    made = admin.call(
        "POST", admin.days_url("calendar-days"), {**work, "affected_registers": 1}, 201
    )
    assert admin.total("Anu A") == (0, 1, 0) and admin.register()["day_name"] == "Sports"
    url = f"/calendar-days/{made['id']}"
    admin.refused("DELETE", url, None, 409, "registers_affected")
    admin.call("DELETE", f"{url}?affected_registers=1", status=204)
    admin.refused("PUT", admin.days_url("weekly-days-off"), body, 409, "changed")


def test_a_holiday_of_one_campus_or_class(admin):
    (there,) = admin.sections(admin.year_, admin.item, "T", campus=1)
    url = admin.days_url("calendar-days")
    holiday = {"kind": "holiday", "name": "Festival", "starts_on": day(-3), "ends_on": day(-2)}
    row = admin.call("POST", url, {**holiday, "campus_id": str(admin.campuses[1])}, 201)
    assert admin.register(-2, section=there)["day"] == "holiday"
    assert admin.register(-2)["day"] == "school_day"
    wider = {"version": 1, "campus_id": None, "class_ids": [admin.item["id"]]}
    admin.call("PATCH", f"/calendar-days/{row['id']}", wider)
    assert admin.register(-2)["day_name"] == "Festival"
    admin.call("POST", url, {**holiday, "ends_on": day(-4)}, 422)
    admin.call("POST", url, {**holiday, "ends_on": day(900)}, 422)
    other = str(admin.org.schools[1].campuses[0])
    admin.call("POST", url, {**holiday, "campus_id": other}, 422)


def test_who_may_change_school_days(admin):
    org = admin.org
    body = {"version": 0, "weekly_off": []}
    for person in (org.person("principal", 0), org.person("school_administrator", 0, 0)):
        other = admin.as_person(person)
        other.get(admin.days_url())
        answer = other.browser.put(admin.days_url("weekly-days-off"), json=body)
        assert answer.status_code == 403


def test_a_planned_year_with_holidays_can_be_deleted_but_marked_dates_stay(admin):
    planned = admin.year("Next", day(201), day(500))
    url = f"/academic-years/{planned['id']}"
    holiday = {"kind": "holiday", "name": "F", "starts_on": day(210), "ends_on": day(210)}
    admin.call("POST", f"{url}/calendar-days", holiday, 201)
    shorter = {"version": 1, "starts_on": day(220)}
    admin.refused("PATCH", url, shorter, 409, "in_use")
    admin.call("DELETE", url, status=204)
    admin.mark()
    admin.refused("DELETE", f"/sections/{admin.a['id']}", None, 409, "in_use")
