"""Story 4: who can be assigned, when it has effect, and what a teacher sees (FR-016 to FR-018)."""

from uuid import uuid4

import pytest

from tests.academic_api import Setup, day


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def owner(org):
    return Setup(org, org.person("organization_administrator"))


@pytest.fixture
def school(owner):
    owner.board()
    year = owner.year_around_today()
    item = owner.classes("Class 8")[0]
    english = owner.teach(year, item, *owner.subjects("English"))["subjects"][0]
    return year, item, english, owner.sections(year, item, "A")[0]


def shown(owner, section):
    found = owner.get(f"/sections/{section['id']}/teachers")
    return found["assignments"][0]["effective"], found["needs_class_teacher"]


def test_only_active_staff_covering_the_campus_can_be_assigned(org, owner, school):
    section = school[3]
    nobody = org.person()
    refused = (
        org.person("teacher", 0, status="inactive").id,
        org.person("teacher", 0, status="invited").id,
        org.person("teacher", 0, 1).id,
        org.person("teacher", 1).id,
        nobody.id,
        uuid4(),
    )
    for user_id in refused:
        answer = owner.assign(section, user_id, day(), status=409)
        assert answer["code"] == "staff_not_available"
    for place in ((0, 0), (0, None), (None, None)):
        owner.assign(section, org.person("teacher", *place), day(), school[2])


def test_no_effect_while_the_account_is_inactive(org, owner, school):
    section = school[3]
    person = org.person("teacher", 0)
    owner.assign(section, person, day())
    assert shown(owner, section) == (True, False)
    owner.call("POST", f"/users/{person.id}/deactivate", {"reason": "Left"})
    assert shown(owner, section) == (False, True)
    owner.call("POST", f"/users/{person.id}/reactivate")
    assert shown(owner, section) == (True, False)


def test_no_effect_without_a_role_at_the_campus(org, owner, school):
    section = school[3]
    person = org.person("teacher", 0, 0)
    owner.assign(section, person, day())
    given = person.browser.get("/me").json()["assignments"][0]["id"]
    owner.call("DELETE", f"/users/{person.id}/assignments/{given}", status=204)
    assert shown(owner, section) == (False, True)
    elsewhere = org.scope_json(org.role("teacher"), 0, 1)
    owner.call("POST", f"/users/{person.id}/assignments", elsewhere, 201)
    assert shown(owner, section) == (False, True)
    here = org.scope_json(org.role("teacher"), 0, 0)
    owner.call("POST", f"/users/{person.id}/assignments", here, 201)
    assert shown(owner, section) == (True, False)


def test_no_effect_while_the_role_itself_is_inactive(org, owner, school):
    section = school[3]
    role = org.custom_role("academic.view")
    owner.assign(section, org.person(role, 0), day())
    assert shown(owner, section) == (True, False)
    body = {"name": "Helper", "permissions": ["academic.view"], "status": "inactive"}
    owner.call("PUT", f"/roles/{role}", body)
    assert shown(owner, section) == (False, True)


def test_an_assignment_gives_no_permission(org, owner, school):
    year, _, english, section = school
    person = Setup(org, org.person("teacher", 0))
    before = person.get("/me")["permissions"]
    owner.assign(section, person.person, day())
    owner.assign(section, person.person, day(), english)
    assert person.get("/me")["permissions"] == before
    url = f"/sections/{section['id']}"
    person.call("GET", f"{url}/teachers", status=403)
    person.call("PATCH", url, {"version": 1, "room": "1"}, 403)
    person.assign(section, person.person, day(), status=403)
    progress = person.get(f"/academic-years/{year['id']}/progress")
    assert progress["sections_without_class_teacher"] is None
    assert progress["sections_needing_teachers"] == []


def test_teachers_see_only_their_own_work_in_the_current_year(org, owner, school):
    _, item, english, section = school
    asha, banu = Setup(org, org.person("teacher", 0)), Setup(org, org.person("teacher", 0))
    owner.assign(section, asha.person, day(-5))
    owner.assign(section, asha.person, day(3), english)
    ended = owner.assign(section, banu.person, day(-5), english)
    owner.call("POST", f"/teacher-assignments/{ended['id']}/end", {"last_day": day(-1)})
    later = owner.year("Next", day(201), day(500))
    future = owner.sections(later, item, "A")[0]
    owner.assign(future, banu.person, day(201))

    mine = asha.get("/me/teaching")
    assert [(w["subject_name"], w["starts_on"]) for w in mine] == [
        (None, day(-5)),
        ("English", day(3)),
    ]
    assert (mine[0]["class_name"], mine[0]["section_name"]) == ("Class 8", "A")
    assert mine[0]["campus_name"] and mine[0]["school_name"]
    assert banu.get("/me/teaching") == []
    owner.call("PATCH", f"/sections/{section['id']}", {"version": 1, "status": "inactive"})
    assert asha.get("/me/teaching") == []


def test_own_work_disappears_with_the_role_at_the_campus(org, owner, school):
    section = school[3]
    person = Setup(org, org.person("teacher", 0, 0))
    owner.assign(section, person.person, day())
    assert len(person.get("/me/teaching")) == 1
    given = person.get("/me")["assignments"][0]["id"]
    owner.call("DELETE", f"/users/{person.person.id}/assignments/{given}", status=204)
    assert person.get("/me/teaching") == []


def test_a_principal_at_one_campus_cannot_reach_another(org, owner, school):
    year, item, _, _ = school
    far = owner.sections(year, item, "A", campus=1)[0]
    made = owner.assign(far, org.person("teacher", 0), day())
    near = Setup(org, org.person("principal", 0, 0))
    near.get(f"/sections/{far['id']}/teachers", 404)
    near.assign(far, org.person("teacher", 0), day(), status=404)
    url = f"/teacher-assignments/{made['id']}"
    near.call("POST", f"{url}/end", {"last_day": day()}, 404)
    near.call("DELETE", url, status=404)
    near.get(f"/campuses/{owner.campuses[1]}/assignable-staff", 404)
    progress = near.get(f"/academic-years/{year['id']}/progress")
    assert progress["sections_without_class_teacher"] == 1
