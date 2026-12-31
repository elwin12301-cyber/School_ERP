"""Story 5: moving students to the next year (FR-025, FR-026, SC-007)."""

import pytest
from sqlalchemy import text

from erp.core.tenancy import tenant_transaction
from erp.modules.students import places
from tests.student_api import Records, day


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def admin(org):
    person = Records(org, org.person("school_administrator", 0))
    person.now, eight, person.a = person.ready("A")
    (nine,) = person.classes("Class 9")
    person.next = person.year("Next", day(201), day(500))
    (person.eight,) = person.sections(person.next, eight, "A")
    (person.nine,) = person.sections(person.next, nine, "A")
    person.children = [
        person.add(n, section_id=person.a["id"]) for n in ("Anu A", "Bala B", "Chitra C")
    ]
    return person


def decide(admin, *decisions, status=200, preview=False):
    body = {
        "to_year_id": admin.next["id"],
        "preview": preview,
        "decisions": [
            {
                "student_id": child["id"],
                "decision": decision,
                "section_id": section and section["id"],
                "leaving_reason": "completed" if decision == "not_continue" else None,
            }
            for child, decision, section in decisions
        ],
    }
    return admin.call("POST", f"/sections/{admin.a['id']}/promotion", body, status)


def this_year(org, admin):
    with tenant_transaction(org.id) as db:
        query = text("SELECT * FROM enrolments WHERE year_id = :y ORDER BY id")
        return [str(r) for r in db.execute(query, {"y": admin.now["id"]})]


def plan(admin):
    return admin.get(f"/sections/{admin.a['id']}/promotion?to_year_id={admin.next['id']}")


def test_promote_repeat_and_not_continue(org, admin):
    proposed = plan(admin)
    assert not proposed["last_class"]
    assert {(s["decision"], s["section_id"]) for s in proposed["students"]} == {
        ("promote", admin.nine["id"])
    }
    before = this_year(org, admin)
    anu, bala, chitra = admin.children
    wanted = [(anu, "promote", admin.nine), (bala, "repeat", admin.eight)]
    counts = decide(admin, *wanted, (chitra, "not_continue", None), preview=True)
    assert not counts["saved"] and counts["promoted"] == counts["repeated"] == 1
    assert admin.listed(admin.nine) == []
    assert decide(admin, *wanted)["undecided"] == 1
    assert this_year(org, admin) == before
    assert admin.listed(admin.nine, 201) == ["Anu A"] and admin.listed(admin.eight) == ["Bala B"]

    url = f"/academic-years/{admin.next['id']}/make-current"
    body = {"version": admin.next["version"], "closes_year_id": admin.now["id"]}
    assert admin.refused("POST", url, body, 409, "students_undecided") == {"students": "1"}
    decide(admin, (chitra, "not_continue", None))
    assert admin.student(chitra)["admissions"][0]["last_day"] == admin.now["ends_on"]
    place = plan(admin)["students"][0]["decided"]  # a mistake is corrected with ordinary tools
    admin.call("DELETE", f"/enrolments/{place['id']}", status=204)
    admin.call("POST", url, {**body, "undecided_students": 1})
    assert this_year(org, admin) == before


def test_one_problem_stops_the_whole_section(org, admin, monkeypatch):
    anu, bala, _ = admin.children
    decide(admin, (anu, "promote", admin.nine))
    twice = [(bala, "promote", admin.nine), (anu, "promote", admin.nine)]
    shown = decide(admin, *twice, preview=True)
    assert shown["problems"] == [{"student_id": anu["id"], "code": "has_place"}]
    decide(admin, *twice, status=409)
    assert admin.student(bala)["place"]["year_id"] == admin.now["id"]
    wrong = decide(admin, (bala, "repeat", admin.nine), preview=True)
    assert wrong["problems"][0]["code"] == "wrong_class"
    real, calls = places.place, []

    def fail(*args, **values):
        calls.append(1)
        if len(calls) == 2:
            raise RuntimeError
        return real(*args, **values)

    monkeypatch.setattr(places, "place", fail)
    chitra = admin.children[2]
    decide(admin, (bala, "promote", admin.nine), (chitra, "promote", admin.nine), status=500)
    assert admin.listed(admin.nine) == ["Anu A"]


def test_the_last_class_completes_school(admin):
    top = admin.get(f"/sections/{admin.nine['id']}")
    assert top["class_name"] == "Class 9"
    later = admin.year("Later", day(501), day(800))
    child = admin.add("Top Child", section_id=admin.nine["id"], joined_on=day())
    found = admin.get(f"/sections/{admin.nine['id']}/promotion?to_year_id={later['id']}")
    assert found["last_class"]
    assert found["students"][0]["student_id"] == child["id"]
    assert found["students"][0]["decision"] == "not_continue"


def test_promotion_to_another_campus_takes_effect_with_the_year(org, admin):
    nine = {"id": admin.nine["class_id"]}
    (there,) = admin.sections(admin.next, nine, "B", campus=1)
    anu, *others = admin.children
    decide(admin, (anu, "promote", there))
    assert admin.search(text="Anu")[0]["campus_id"] == str(admin.campuses[0])
    body = {"version": 1, "closes_year_id": admin.now["id"], "undecided_students": len(others)}
    admin.call("POST", f"/academic-years/{admin.next['id']}/make-current", body)
    assert admin.search(text="Anu")[0]["campus_id"] == str(admin.campuses[1])
    keeper = Records(org, org.person("principal", 0, 0))
    keeper.student(anu, 404)
