"""Story 3: today's counts, unmarked sections and absences."""

import pytest

from tests.attendance_api import Attendance


@pytest.fixture
def org(world):
    return world.org()


def test_the_day_of_a_campus(org):
    admin = Attendance(org, org.person("school_administrator", 0))
    admin.school("Anu A", "Bala B", "Chitra C", sections=("A", "B"))
    teacher = admin.class_teacher()
    admin.add("Deepa D", section_id=admin.sections_[1]["id"])
    teacher.mark(Bala="absent", Chitra="leave")
    url = f"/campuses/{admin.campuses[0]}"
    a, b = admin.get(f"{url}/attendance")["sections"]
    assert a["marked"] and a["counts"]["absent"] == a["counts"]["leave"] == 1
    assert a["class_teacher"] == "Asha Example" and b["class_teacher"] is None
    assert not b["marked"] and b["counts"]["not_marked"] == 1

    (absent,) = admin.get(f"{url}/absences")
    assert absent["full_name"] == "Bala B" and absent["last_result"] is None
    assert absent["main_contact"]["phone"] == "+919876543210"
    call = {"student_id": absent["student_id"], "result": "not_reached"}
    admin.call("POST", admin.url() + "/contacts", call, 201)
    reached = {**call, "result": "reached", "kind": "illness"}
    teacher.call("POST", admin.url() + "/contacts", reached, 201)
    (absent,) = teacher.get(f"{url}/absences")
    assert absent["last_result"]["result"] == "reached"
    assert [x["section_id"] for x in teacher.get(f"{url}/attendance")["sections"]] == [
        a["section_id"]
    ]
    present = {**call, "student_id": admin.kids["Anu A"]["id"]}
    admin.refused("POST", admin.url() + "/contacts", present, 409, "status_conflict")

    clerk = org.custom_role("student.view", "student.view_all", "attendance.view",
                            "attendance.view_all")  # fmt: skip
    clerk = admin.as_person(org.person(clerk, 0))
    assert clerk.get(f"{url}/absences")[0]["main_contact"] is None
    nameless = org.custom_role("attendance.view", "attendance.view_all")
    nameless = admin.as_person(org.person(nameless, 0))
    assert nameless.get(f"{url}/absences") == []
    for role in ("accountant", "librarian"):
        other = admin.as_person(org.person(role, 0))
        assert other.browser.get(f"{url}/attendance").status_code == 403
    elsewhere = admin.as_person(org.person("principal", 0, 1))
    elsewhere.get(f"{url}/attendance", 404)
    assert org.events("absence.contacted")[0].new_values["result"] == "not_reached"
    assert org.world.mailbox == []  # nothing is sent to anyone (FR-018)
