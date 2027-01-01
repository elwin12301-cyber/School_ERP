"""Story 6: areas without marks, and remarks (FR-012)."""

import pytest

from tests.exam_api import Exams


@pytest.fixture
def admin(world):
    org = world.org()
    return Exams(org, org.person("school_administrator", 0)).ready_for_exams("Anu A", "Bala B")


def url(person, query=True):
    return f"/sections/{person.a['id']}/assessments" + (person.period() if query else "")


def save(person, name, status=200, version=0, **given):
    student = {"student_id": person.id(name), "version": version, **given}
    body = {"kind": "exam", "period_id": person.half["id"], "students": [student]}
    return person.call("PUT", url(person, False), body, status)


def grade(person, value):
    return [{"area_id": person.area["id"], "grade": value}]


def test_the_class_teacher_gives_grades_and_remarks(admin):
    teacher = admin.teacher()
    found = teacher.get(url(teacher))
    assert found["grades"] == ["Good", "Fair"] and [a["name"] for a in found["areas"]] == [
        "Discipline"
    ]
    saved = save(teacher, "Anu A", grades=grade(teacher, "Good"), remark="Works well")
    anu = next(s for s in saved["students"] if s["full_name"] == "Anu A")
    assert anu["grades"][0]["grade"] == "Good" and anu["remark"] == "Works well"
    save(teacher, "Anu A", 409, grades=grade(teacher, "Fair"))
    again = save(teacher, "Anu A", version=1, remark="Works very well")
    assert next(s for s in again["students"] if s["version"] == 2)["grades"][0]["grade"] == "Good"
    save(teacher, "Anu A", 422, version=2, grades=grade(teacher, "Superb"))
    assert "Works well" not in str([e.new_values for e in admin.org.events("assessment.saved")])


def test_subject_teachers_give_none(admin):
    maths = admin.teacher("Maths")
    maths.get(url(maths), 404)
    save(maths, "Anu A", 404, remark="Good")
    principal = admin.as_person(admin.org.person("principal", 0))
    assert principal.get(url(principal))["published"] is False
    save(principal, "Anu A", 403, remark="Good")


def test_required_before_publishing_and_corrected_after(admin):
    settings = f"/schools/{admin.school_id}/exam-settings"
    admin.call("PATCH", settings, {"version": 0, "areas_required": True, "remarks_required": True})
    admin.fill(Maths={"Anu A": (60, 15), "Bala B": (50, 15)}, Science={"Anu A": 70, "Bala B": 60})
    principal = admin.as_person(admin.org.person("principal", 0))
    teacher = admin.teacher()
    save(teacher, "Anu A", grades=grade(teacher, "Good"), remark="Works well")
    seen = principal.preview()
    assert seen["required_missing"] == 2
    bala = next(s for s in seen["students"] if s["content"]["full_name"] == "Bala B")
    assert {"area_missing", "remark_missing"} <= set(bala["notices"])
    assert principal.publish(status=409)["code"] == "remarks_missing"
    save(teacher, "Bala B", grades=grade(teacher, "Fair"), remark="Needs practice")
    principal.publish()
    card = principal.cards()["Anu A"]
    assert card["content"]["areas"][0]["grade"] == "Good"
    assert save(teacher, "Anu A", 409, version=1, remark="Good")["code"] == "result_published"

    asked = teacher.correct(card, kind="remark", remark="Works carefully")
    principal.decide(asked)
    card = principal.cards()["Anu A"]
    assert card["content"]["remark"] == "Works carefully" and card["revision"] == 2
    area = {"kind": "area_grade", "area_id": admin.area["id"], "grade": "Fair"}
    principal.decide(teacher.correct(card, **area))
    card = principal.cards()["Anu A"]
    assert card["content"]["areas"][0]["grade"] == "Fair" and card["revision"] == 3
    assert teacher.correct(card, 422, **{**area, "grade": "X"})["fields"] == {"grade": "unknown"}
    found = teacher.get(url(teacher))
    anu = next(s for s in found["students"] if s["full_name"] == "Anu A")
    assert anu["remark"] == "Works carefully" and anu["grades"][0]["grade"] == "Fair"
