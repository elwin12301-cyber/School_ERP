"""Story 6: months, percentages, low attendance and downloads. Numbers were worked out by hand."""

import io
from datetime import date

import openpyxl
import pytest

from tests.attendance_api import Attendance
from tests.student_api import day


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def admin(org):
    person = Attendance(org, org.person("school_administrator", 0))
    person.school("Anu A", "Bala B", sections=("A", "B"))
    person.limit(7)
    return person


def test_percentages_by_hand(admin):
    admin.mark(-4, Anu="absent", Bala="half_day")
    admin.mark(-3, Anu="late", Bala="leave")
    admin.mark(-1, Anu="present", Bala="absent")
    # day -2 is not marked, and so counts for nobody
    assert admin.total("Anu A") == (2, 3, 66.6)
    assert admin.total("Bala B") == (0.5, 3, 16.6)
    holiday = {"kind": "holiday", "name": "F", "starts_on": day(-4), "ends_on": day(-4)}
    url = admin.days_url("calendar-days")
    admin.call("POST", url, {**holiday, "affected_registers": 1}, 201)
    assert admin.total("Anu A") == (2, 2, 100) and admin.total("Bala B") == (0, 2, 0)


def test_joining_and_moving(admin):
    b = admin.sections_[1]
    late = admin.add("Chitra C", section_id=admin.a["id"], joined_on=day(-1))
    admin.kids["Chitra C"] = late
    admin.mark(-3, Anu="absent")
    admin.mark(-1)
    assert admin.total("Chitra C") == (1, 1, 100)
    place = admin.student(admin.kids["Anu A"])["place"]
    move = {"version": place["version"], "section_id": b["id"], "starts_on": day(-1)}
    admin.call("POST", f"/enrolments/{place['id']}/move", move)
    # Marked present in the old section on the day of the move: kept, and no longer counted.
    assert admin.total("Anu A") == (0, 1, 0)
    admin.mark(-1, section=b)
    assert admin.total("Anu A") == (1, 2, 50)
    days = admin.get(
        f"/students/{admin.kids['Anu A']['id']}/attendance?year_id={admin.year_['id']}"
    )["days"]
    assert [d["counts"] for d in days].count(False) == 1


def test_the_month_and_its_file(org, admin):
    on = -1 if day(-1)[:7] == day()[:7] else 0
    admin.mark(on, Bala="absent")
    found = admin.month(on)
    index = date.fromisoformat(day(on)).day - 1
    rows = {r["full_name"]: r for r in found["students"]}
    assert rows["Bala B"]["marks"][index] == "absent" and rows["Anu A"]["marks"][index] == "present"
    assert found["days"][index]["marked"] and rows["Anu A"]["held"] == 1
    url = f"/sections/{admin.a['id']}/attendance-month/file?month={day(on)[:7]}"
    answer = admin.browser.get(url)
    sheet = openpyxl.load_workbook(io.BytesIO(answer.content)).worksheets[0]
    lines = {row[1]: row for row in sheet.iter_rows(values_only=True)}
    assert lines["Bala B"][2 + index] == "A" and lines["Bala B"][-1] == 0
    assert lines["Anu A"][-3:] == (1, 1, 100)
    assert org.events("attendance.downloaded")[0].new_values["students"] == 2
    teacher = admin.class_teacher()
    assert teacher.browser.get(url).status_code == 403
    assert len(teacher.month(on)["students"]) == 2
    org.stale(admin.person)
    admin.refused("GET", url, None, 403, "reauthentication_required")


def test_low_attendance(org, admin):
    url = f"/campuses/{admin.campuses[0]}/low-attendance?year_id={admin.year_['id']}"
    for on in (-4, -3, -2, -1):
        admin.mark(on, Bala="absent" if on == -1 else "present", Anu="present")
    assert admin.get(url) == {"limit": None, "students": []}
    admin.limit(7, 75)
    assert admin.get(url)["students"] == []  # Bala has exactly 75%
    admin.limit(7, 76)
    (low,) = admin.get(url)["students"]
    assert (low["full_name"], low["attended"], low["held"], low["percentage"]) == (
        "Bala B",
        3,
        4,
        75,
    )
    assert len(admin.get(f"{url}&class_id={admin.item['id']}")["students"]) == 1
    teacher = admin.class_teacher()
    assert teacher.browser.get(url).status_code == 403
