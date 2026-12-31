"""Story 5: leave."""

import pytest

from tests.attendance_api import Attendance
from tests.student_api import day


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def admin(org):
    return Attendance(org, org.person("school_administrator", 0)).school("Anu A", "Bala B")


def leave(person, admin, first, last, status=201, **extra):
    url = f"/students/{admin.kids['Anu A']['id']}/leaves"
    body = {"first_day": day(first), "last_day": day(last), "kind": "illness", "asked_by": "Meena"}
    return person.call("POST", url, {**body, **extra}, status)


def test_leave_explains_absences_and_is_proposed(admin):
    teacher = admin.class_teacher()
    teacher.mark(Anu="absent")
    row = leave(teacher, admin, 0, 2)
    assert teacher.statuses()["Anu"] == "leave"
    assert teacher.get(teacher.url() + "/changes")[0]["before"] == "absent"
    assert admin.register(1)["students"][0]["proposed"] == "leave"
    assert admin.register(3)["students"][0]["proposed"] == "present"
    shorter = {"version": 1, "first_day": day(1)}
    teacher.call("PATCH", f"/leaves/{row['id']}", shorter)
    assert teacher.statuses()["Anu"] == "absent"
    teacher.call("PATCH", f"/leaves/{row['id']}", {"version": 2, "first_day": day()})
    assert teacher.statuses()["Anu"] == "leave"
    done = teacher.call("POST", f"/leaves/{row['id']}/cancel", {"version": 3})
    assert done["status"] == "cancelled" and teacher.statuses()["Anu"] == "absent"
    assert admin.register(1)["students"][0]["proposed"] == "present"
    leave(teacher, admin, 0, 2)
    assert len(teacher.get(f"/students/{admin.kids['Anu A']['id']}/leaves")) == 2


def test_leave_never_overlaps_and_marks_someone_who_came(admin):
    admin.mark(Anu="present")
    leave(admin, admin, 0, 2)
    assert admin.statuses()["Anu"] == "present"  # leave changes only absences
    leave(admin, admin, 2, 4, 409)
    leave(admin, admin, 5, 4, 422)
    leave(admin, admin, 5, 400, 422)


def test_old_absences_cannot_be_cleaned_up_with_leave(org, admin):
    teacher = admin.class_teacher()
    admin.mark(-3, reason="Late entry", Anu="absent")
    url = f"/students/{admin.kids['Anu A']['id']}/leaves"
    body = {"first_day": day(-3), "last_day": day(-3), "kind": "family", "asked_by": "M"}
    teacher.refused("POST", url, body, 403, "edit_time_over")
    assert admin.statuses(-3)["Anu"] == "absent"
    admin.refused("POST", url, body, 422, "reason_required")
    admin.call("POST", url, {**body, "reason": "Letter received"}, 201)
    assert admin.statuses(-3)["Anu"] == "leave"
    assert admin.get(admin.url(-3) + "/changes")[0]["reason"] == "Letter received"


def test_only_for_students_within_reach(org, admin):
    stranger = admin.as_person(org.person("teacher", 0))
    leave(stranger, admin, 0, 0, 404)
    keeper = admin.as_person(org.person("principal", 0, 1))
    leave(keeper, admin, 0, 0, 404)
