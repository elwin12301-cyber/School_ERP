"""Story 2: entering and submitting marks (FR-007 to FR-011, R5, R10)."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from tests.exam_api import Exams, day, units


@pytest.fixture
def admin(world):
    org = world.org()
    return Exams(org, org.person("school_administrator", 0)).ready_for_exams("Anu A", "Bala B")


@pytest.fixture
def maths(admin):
    return admin.teacher("Maths")


def marks(person, name="Anu A", **where):
    row = next(s for s in person.sheet(**where)["students"] if s["full_name"] == name)
    return [m["value"] if m["state"] == "mark" else m["state"] for m in row["marks"]]


def test_a_teacher_sees_only_their_own_sheets(admin, maths):
    found = maths.get("/my-mark-sheets")
    assert [(s["exam_name"], s["subject_name"], s["status"]) for s in found] == [
        ("Half-yearly", "Maths", "not_started"),
        ("Annual", "Maths", "not_started"),
    ]
    assert found[0]["students"] == 2 and found[0]["teacher"] == "Asha Example"
    assert maths.sheet()["can"] == ["enter", "submit"]
    maths.get(maths.url("Science"), 404)
    maths.get(maths.url("Maths", section=maths.b), 404)
    maths.call("PUT", maths.url("Science"), {"students": [{
        "student_id": maths.id("Anu A"), "version": 0, "marks": []}]}, 404)  # fmt: skip
    assert admin.get("/my-mark-sheets") == []


def test_a_class_teacher_does_not_see_unpublished_marks_of_others(admin):
    admin.teacher().get(admin.url(), 404)


def test_marks_absent_and_exempt(maths):
    found = maths.enter("Maths", {"Anu A": (45.5, "absent"), "Bala B": ("exempt", 0)})
    assert found["problems"] == [] and found["sheet"]["summary"]["entered"] == 2
    assert marks(maths) == [4550, "absent"] and marks(maths, "Bala B") == ["exempt", 0]
    assert found["sheet"]["summary"]["status"] == "in_progress"
    maths.enter("Maths", {"Anu A": (None, 10)})
    assert marks(maths) == ["empty", 1000]


def test_one_problem_does_not_stop_the_others(maths):
    found = maths.enter("Maths", {"Anu A": (81, 10), "Bala B": (70, 20)})
    (problem,) = found["problems"]
    assert problem["code"] == "above_maximum" and problem["student_id"] == maths.id("Anu A")
    assert problem["part_id"] == found["sheet"]["parts"][0]["id"]
    assert marks(maths) == ["empty", "empty"] and marks(maths, "Bala B") == [7000, 2000]
    part = found["sheet"]["parts"][0]["id"]
    for wrong in (-1, 1.5, "x"):
        row = {"part_id": part, "state": "mark", "value": wrong}
        student = {"student_id": maths.id("Anu A"), "version": 0, "marks": [row]}
        maths.call("PUT", maths.url(), {"students": [student]}, 422)


def test_sending_again_after_a_lost_answer(maths):
    first = {"Anu A": 0, "Bala B": 0}
    given = {"Anu A": (40, 10), "Bala B": (50, 20)}
    maths.enter("Maths", given)
    again = maths.enter("Maths", given, versions=first)
    assert again["problems"] == [] and again["sheet"]["version"] == 2
    history = maths.get(f"{maths.url()}/changes")
    assert len(history) == 4 and {h["action"] for h in history} == {"entered"}


def test_an_older_copy_is_refused_for_that_student_only(maths):
    maths.enter("Maths", {"Anu A": (40, 10)})
    found = maths.enter("Maths", {"Anu A": (41, 10), "Bala B": (50, 20)}, versions={"Anu A": 0})
    assert [p["code"] for p in found["problems"]] == ["changed"]
    assert marks(maths) == [4000, 1000] and marks(maths, "Bala B") == [5000, 2000]


def test_two_people_save_at_the_same_moment(admin, maths):
    people = [maths, admin]
    sheet = maths.sheet()
    part = sheet["parts"][0]["id"]

    def save(number):
        mark = {"part_id": part, **units(number)}
        row = {"student_id": maths.id("Anu A"), "version": 0, "marks": [mark]}
        answer = people[number % 2].browser.put(maths.url(), json={"students": [row]})
        assert answer.status_code == 200, answer.text
        return [p["code"] for p in answer.json()["problems"]]

    with ThreadPoolExecutor(6) as pool:
        found = list(pool.map(save, range(10, 16)))
    assert found.count([]) == 1 and found.count(["changed"]) == 5


def test_submitting_needs_every_mark(maths):
    maths.enter("Maths", {"Anu A": (40, 10), "Bala B": (50,)})
    assert maths.submit("Maths", status=409)["fields"] == {"students": "Bala B"}
    maths.enter("Maths", {"Bala B": (50, "absent")})
    done = maths.submit("Maths")
    assert done["summary"]["status"] == "submitted" and done["can"] == []
    answer = maths.enter("Maths", {"Anu A": (41, 10)}, status=409)
    assert answer["code"] == "sheet_submitted"
    assert maths.submit("Maths", status=409)["code"] == "sheet_submitted"
    assert len(maths.org.events("marks.started")) == len(maths.org.events("marks.submitted")) == 1


def test_only_students_who_take_the_subject(admin):
    art = admin.teacher("Art")
    assert art.sheet("Art")["students"] == []
    place = admin.kids["Anu A"]["place"]["id"]
    chosen = {"version": 0, "class_subject_ids": [admin.subject["Art"]]}
    admin.call("PUT", f"/enrolments/{place}/choices", chosen)
    assert [s["full_name"] for s in art.sheet("Art")["students"]] == ["Anu A"]
    found = admin.enter("Art", {"Anu A": 70, "Bala B": 60})
    assert [p["code"] for p in found["problems"]] == ["not_listed"]


def test_the_list_follows_the_last_day_of_the_exam(admin, maths):
    late = admin.add("Late L", joined_on=day(-3), section_id=admin.a["id"])
    admin.kids["Late L"] = maths.kids["Late L"] = late
    assert [s["full_name"] for s in maths.sheet()["students"]] == ["Anu A", "Bala B"]
    names = [s["full_name"] for s in maths.sheet(exam=maths.annual)["students"]]
    assert names == ["Anu A", "Bala B", "Late L"]
    found = admin.enter("Maths", {"Late L": (40, 10)})
    assert [p["code"] for p in found["problems"]] == ["not_listed"]

    extra = {"student_id": late["id"], "section_id": admin.a["id"], "reason": "Took it elsewhere"}
    url = f"/exams/{admin.half['id']}/extra-students"
    maths.call("POST", url, extra, 403)
    admin.call("POST", url, extra, 204)
    assert admin.call("POST", url, extra, 422)["fields"] == {"student_id": "already_listed"}
    assert maths.enter("Maths", {"Late L": (40, 10)})["problems"] == []


def test_a_teacher_who_no_longer_teaches_loses_access(admin, maths):
    (work,) = [
        t
        for t in admin.get(f"/sections/{admin.a['id']}/teachers")["assignments"]
        if t["user_id"] == str(maths.person.id)
    ]
    admin.call("POST", f"/teacher-assignments/{work['id']}/end", {"last_day": day(-1)})
    maths.get(maths.url(), 404)
    assert maths.get("/my-mark-sheets") == []


def test_a_closed_school_takes_no_marks(admin, maths):
    maths.enter("Maths", {"Anu A": (40, 10)})
    owner = admin.as_person(admin.org.person("organization_administrator"))
    platform = admin.org.world.platform_admin().browser
    answer = platform.post(
        f"/platform/organizations/{admin.org.id}/schools/{admin.school_id}/suspend",
        json={"reason": "testing"},
    )
    assert answer.status_code < 300, answer.text
    answer = owner.enter("Maths", {"Anu A": (41, 10)}, status=409)
    assert answer["code"] == "school_suspended"
    assert owner.sheet()["version"] == 2
