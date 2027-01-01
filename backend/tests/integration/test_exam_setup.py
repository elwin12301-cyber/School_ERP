"""Story 1: scales, areas, exams and plans (FR-001 to FR-006, R4, R8)."""

import pytest

from tests.exam_api import BANDS, Exams, day


@pytest.fixture
def admin(world):
    org = world.org()
    return Exams(org, org.person("school_administrator", 0)).ready_for_exams("Anu A", "Bala B")


@pytest.fixture
def part(admin):
    """The parts of a subject in the first exam."""

    def find(exams, name="Maths"):
        subjects = exams[0]["subjects"]
        return next(s for s in subjects if s["class_subject_id"] == admin.subject[name])["parts"]

    return find


def test_settings_start_as_usual_and_change(admin):
    url = f"/schools/{admin.school_id}/exam-settings"
    found = admin.get(url)
    assert found["version"] == 0 and not found["ranks"] and found["card"]["marks"]
    card = {**found["card"], "marks": False}
    changed = admin.call("PATCH", url, {"version": 0, "ranks": True, "card": card})
    assert changed["version"] == 1 and changed["ranks"] and not changed["card"]["marks"]
    admin.refused("PATCH", url, {"version": 0, "ranks": False}, 409, "changed")
    event = admin.org.events("exam_settings.updated")[0]
    assert "marks" in event.old_values["card"] and "marks" not in event.new_values["card"]


@pytest.mark.parametrize(
    ("bands", "problem"),
    [
        ([("A", 50), ("B", 10)], "must_start_at_zero"),
        ([("A", 50), ("B", 50), ("C", 0)], "overlap"),
        ([("A", 50), ("a", 0)], "same_name"),
    ],
)
def test_a_scale_has_no_gap_or_overlap(admin, bands, problem):
    assert admin.grading("Wrong", bands, status=422)["fields"] == {"bands": problem}


def test_scales_and_areas(admin):
    mixed = admin.grading("Other", [("C", 0), ("A", 75), ("B", 50)])
    assert [b["grade"] for b in mixed["bands"]] == ["A", "B", "C"] and not mixed["in_use"]
    admin.grading("Other", BANDS, status=409)
    url = f"/grading-scales/{mixed['id']}"
    body = {"version": 1, "bands": [{"grade": "P", "from_percent": 0, "description": "Passed"}]}
    assert admin.call("PATCH", url, body)["bands"][0]["description"] == "Passed"
    assert admin.call("PATCH", url, {"version": 2, "status": "inactive"})["status"] == "inactive"
    refused = admin.save_plan(422, version=1, scale_id=mixed["id"])
    assert refused["fields"] == {"scale_id": "unknown"}
    area = f"/co-scholastic-areas/{admin.area['id']}"
    assert admin.call("PATCH", area, {"version": 1, "name": "Conduct"})["name"] == "Conduct"


def test_exams_stay_inside_the_year_and_term(admin):
    assert admin.exam("Late", 190, 210, status=422)["fields"] == {"starts_on": "outside_dates"}
    assert admin.exam("Back", 10, 5, status=422)["fields"] == {"ends_on": "before_start"}
    wrong = admin.exam("X", 10, 12, admin.terms["First term"], status=422)
    assert wrong["fields"] == {"term_id": "outside_dates"}
    admin.exam("Annual", 10, 12, status=409)
    extra = admin.exam("Unit test", 10, 12)
    url = f"/exams/{extra['id']}"
    body = {"version": 1, "term_id": admin.terms["Second term"], "position": 1}
    assert admin.call("PATCH", url, body)["version"] == 2
    listed = admin.get(f"/academic-years/{admin.year_['id']}/exams")
    assert [e["name"] for e in listed] == ["Half-yearly", "Unit test", "Annual"]
    admin.call("DELETE", url, status=204)
    admin.refused("DELETE", f"/exams/{admin.half['id']}", None, 409, "in_use")
    year = f"/academic-years/{admin.year_['id']}"
    shorter = {"version": admin.year_["version"], "starts_on": day(-25), "terms": []}
    admin.refused("PATCH", year, shorter, 409, "in_use")
    terms = [
        {k: t[k] for k in ("id", "name", "starts_on", "ends_on")} for t in admin.year_["terms"]
    ]
    moved = [{**terms[0], "ends_on": day(-25)}, terms[1]]
    body = {"version": admin.year_["version"], "terms": moved}
    admin.refused("PATCH", year, body, 409, "in_use")


def test_a_plan_shows_the_weights_of_the_term(admin, part):
    plan = admin.get(admin.plan_url)
    assert plan["version"] == 1 and not plan["published"]
    assert [e["weight"] for e in plan["exams"]] == [40, 60]
    assert [t["percent"] for t in plan["term_weights"]] == [100, 100]
    maths = part(plan["exams"])
    assert [(p["name"], p["maximum"]) for p in maths] == [("Theory", 8000), ("Practical", 2000)]


def test_impossible_plans(admin, part):
    def refused(problem, **changes):
        answer = admin.save_plan(422, version=1, **changes)
        assert problem in answer["fields"].values(), answer

    body = admin.plan_body((40, 50))
    refused("weights_not_100", exams=body["exams"])
    refused("two_decimals", pass_percent=33.333)
    exams = admin.plan_body()["exams"]
    part(exams)[0]["pass_mark"] = 9000
    refused("pass_mark_too_high", exams=exams)
    exams = admin.plan_body()["exams"]
    part(exams)[1]["name"] = "theory"
    refused("same_name", exams=exams)
    exams = admin.plan_body()["exams"]
    part(exams)[0]["id"] = admin.area["id"]
    refused("unknown_part", exams=exams)
    refused("unknown_subject", subjects=admin.plan_body()["subjects"][:1])
    refused("required", area_scale_id=None)
    refused("unknown", area_scale_id=admin.scale["id"])
    admin.save_plan(409)  # an old version


def test_parts_keep_their_marks_when_renamed(admin, part):
    admin.enter("Maths", {"Anu A": (60, 15)})
    plan = admin.current_plan()
    first, second = part(plan["exams"])
    first["name"], second["name"] = second["name"], first["name"]
    saved = admin.call("PUT", admin.plan_url, plan)
    assert [p["name"] for p in part(saved["exams"])] == ["Practical", "Theory"]
    marks = next(s for s in admin.sheet()["students"] if s["full_name"] == "Anu A")["marks"]
    assert [m["value"] for m in marks] == [6000, 1500]


def test_changes_with_marks_are_shown_first(admin, part):
    admin.enter("Maths", {"Anu A": (60, 15)})
    plan = admin.current_plan()
    part(plan["exams"])[0]["maximum"] = 9000
    shown = admin.call("PUT", admin.plan_url, {**plan, "preview": True})
    assert shown["affected_sheets"] == 1 and admin.get(admin.plan_url)["version"] == 1
    fields = admin.refused("PUT", admin.plan_url, plan, 409, "marks_affected")
    assert fields == {"count": "1"}
    assert admin.call("PUT", admin.plan_url, {**plan, "affected_seen": 1})["version"] == 2

    plan = admin.current_plan()
    part(plan["exams"])[0]["maximum"] = 5000
    answer = admin.call("PUT", admin.plan_url, {**plan, "affected_seen": 1}, 422)
    assert answer["fields"] == {"exams": "below_entered_marks"}
    plan = admin.current_plan()
    part(plan["exams"]).pop()
    admin.refused("PUT", admin.plan_url, {**plan, "affected_seen": 1}, 409, "in_use")
    # Another subject has no marks, so its change needs no confirmation.
    plan = admin.current_plan()
    part(plan["exams"], "Science")[0]["maximum"] = 5000
    assert admin.call("PUT", admin.plan_url, plan)["version"] == 3


def test_copying_to_another_class_and_year(admin):
    (ninth,) = admin.classes("Class 9")
    url = f"{admin.plan_url}/copy"
    listed = admin.get(f"/schools/{admin.school_id}/subjects")
    admin.teach(admin.year_, ninth, *[x for x in listed if x["name"] in ("Maths", "Science")])
    body = {"to_year_id": admin.year_["id"], "to_class_ids": [ninth["id"]]}
    shown = admin.call("POST", url, {**body, "preview": True})
    assert not shown["saved"] and shown["left_out"] == ["Art"] and len(shown["plans"]) == 1
    saved = admin.call("POST", url, body)
    assert saved["saved"] and len(saved["plans"][0]["subjects"]) == 2
    admin.refused("POST", url, body, 409, "in_use")
    later = admin.year("Next year", day(201), day(500))
    subjects = [x for x in listed if x["name"] in ("Maths", "Science", "Art")]
    admin.teach(later, admin.item, *subjects)
    body = {"to_year_id": later["id"], "to_class_ids": [admin.item["id"]]}
    missing = admin.call("POST", url, body)
    assert not missing["saved"] and missing["left_out"] == ["Annual", "Half-yearly"]


def test_only_administrators_set_up_exams(admin):
    for role in ("teacher", "principal"):
        other = admin.as_person(admin.org.person(role, 0))
        assert other.get(admin.plan_url)["version"] == 1
        other.call("PUT", admin.plan_url, other.plan_body(), 403)
        other.grading("Mine", BANDS, status=403)
    stranger = admin.as_person(admin.org.person("accountant", 0))
    stranger.get(admin.plan_url, 403)
    elsewhere = admin.as_person(admin.org.person("school_administrator", 1))
    elsewhere.get(admin.plan_url, 404)
