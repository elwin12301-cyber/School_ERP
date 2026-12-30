"""Story 2: sections of each campus (FR-010, FR-011, FR-021)."""

import pytest

from tests.academic_api import Setup


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def admin(org):
    return Setup(org, org.person("school_administrator", 0))


@pytest.fixture
def class_8(admin):
    admin.board()
    return admin.classes("Class 8")[0]


@pytest.fixture
def year(admin):
    return admin.year()


def url(year):
    return f"/academic-years/{year['id']}/sections"


def body(item, admin, *sections, campus=0):
    return {
        "class_id": item["id"],
        "campus_id": str(admin.campuses[campus]),
        "sections": list(sections),
    }


def test_several_sections_are_added_together(org, admin, year, class_8):
    details = {"capacity": 40, "medium": "English", "room": "12"}
    wanted = [{"name": n, **details} for n in ("C", "A", "B")]
    added = admin.call("POST", url(year), body(class_8, admin, *wanted), 201)
    assert {s["capacity"] for s in added} == {40}
    listed = admin.get(url(year))
    assert [(s["class_name"], s["name"], s["medium"]) for s in listed] == [
        ("Class 8", n, "English") for n in "ABC"
    ]
    assert admin.get(f"/sections/{listed[0]['id']}") == listed[0]
    events = org.events("section.created")
    assert len(events) == 3
    assert events[0].campus_id == admin.campuses[0]


def test_all_the_sections_are_created_or_none(admin, year, class_8):
    admin.sections(year, class_8, "A")
    request = body(class_8, admin, {"name": "B"}, {"name": "A"})
    assert admin.refused("POST", url(year), request, 409, "name_taken") == {"item": "A"}
    twice = body(class_8, admin, {"name": "D"}, {"name": "D"})
    assert admin.refused("POST", url(year), twice, 409, "name_taken") == {"item": "D"}
    admin.call("POST", url(year), body(class_8, admin, {"name": "E", "capacity": 0}), 422)
    assert [s["name"] for s in admin.get(url(year))] == ["A"]


def test_the_same_name_is_free_at_another_campus_class_or_year(admin, year, class_8):
    class_9 = admin.classes("Class 9")[0]
    later = admin.year("2027-28", "2027-06-01", "2028-03-31")
    admin.sections(year, class_8, "A")
    admin.sections(year, class_8, "A", campus=1)
    admin.sections(year, class_9, "A")
    admin.sections(later, class_8, "A")
    by_campus = admin.get(f"{url(year)}?campus_id={admin.campuses[1]}")
    assert len(by_campus) == 1
    assert len(admin.get(f"{url(year)}?class_id={class_8['id']}")) == 2


def test_one_section_can_stay_unnamed(admin, year, class_8):
    assert admin.sections(year, class_8, None)[0]["name"] is None
    admin.sections(year, class_8, None, status=409)
    admin.sections(year, class_8, None, campus=1)


def test_a_campus_shows_and_changes_only_its_own_sections(org, admin, year, class_8):
    first = admin.sections(year, class_8, "A")[0]
    second = admin.sections(year, class_8, "A", campus=1)[0]
    # The standard administrator role is given for a school, so a custom role covers one campus.
    role = org.custom_role("academic.view", "section.manage")
    keeper = Setup(org, org.person(role, 0, 0))
    assert [s["id"] for s in keeper.get(url(year))] == [first["id"]]
    invented = f"/sections/{year['id']}"
    for method, change in (("GET", None), ("PATCH", {"version": 1, "room": "X"}), ("DELETE", None)):
        hidden = keeper.call(method, f"/sections/{second['id']}", change, 404)
        missing = keeper.call(method, invented, change, 404)
        assert {**hidden, "request_id": ""} == {**missing, "request_id": ""}
    keeper.call("PATCH", f"/sections/{first['id']}", {"version": 1, "room": "7"})
    keeper.sections(year, class_8, "B")
    request = body(class_8, admin, {"name": "C"}, campus=1)
    assert keeper.refused("POST", url(year), request, 422, "invalid") == {"campus_id": "unknown"}


def test_a_campus_of_another_school_is_refused(org, admin, year, class_8):
    request = {**body(class_8, admin, {"name": "A"}), "campus_id": str(org.schools[1].campuses[0])}
    assert admin.refused("POST", url(year), request, 422, "invalid") == {"campus_id": "unknown"}


def test_details_can_change_and_be_cleared(org, admin, year, class_8):
    section = admin.sections(year, class_8, "A")[0]
    path = f"/sections/{section['id']}"
    changed = admin.call("PATCH", path, {"version": 1, "capacity": 45, "room": "3"})
    assert (changed["capacity"], changed["room"], changed["version"]) == (45, "3", 2)
    cleared = admin.call("PATCH", path, {"version": 2, "name": None, "capacity": None})
    assert (cleared["name"], cleared["capacity"], cleared["room"]) == (None, None, "3")
    event = org.events("section.updated")[0]
    assert event.old_values == {"capacity": None, "room": None}
    assert event.new_values == {"capacity": 45, "room": "3"}


def test_a_section_in_use_is_deactivated_instead_of_deleted(org, admin):
    setup = org.academics()
    path = f"/sections/{setup.section_id}"
    admin.refused("DELETE", path, None, 409, "in_use")
    assert admin.call("PATCH", path, {"version": 1, "status": "inactive"})["status"] == "inactive"
    assert admin.call("PATCH", path, {"version": 2, "status": "active"})["status"] == "active"


def test_an_unused_section_is_deleted(org, admin, year, class_8):
    section = admin.sections(year, class_8, "A")[0]
    admin.call("DELETE", f"/sections/{section['id']}", status=204)
    assert admin.get(url(year)) == []
    assert org.events("section.deleted")[0].old_values["class"] == "Class 8"


def test_nothing_changes_at_an_inactive_campus(org, admin, year, class_8):
    section = admin.sections(year, class_8, "A")[0]
    owner = Setup(org, org.person("organization_administrator"))
    owner.call("PATCH", f"/campuses/{admin.campuses[0]}", {"status": "inactive"})
    change = {"version": 1, "room": "9"}
    owner.refused("PATCH", f"/sections/{section['id']}", change, 409, "status_conflict")
    owner.sections(year, class_8, "B", status=409)
    assert len(owner.get(url(year))) == 1


def test_progress_counts_only_visible_sections(org, admin, year, class_8):
    admin.sections(year, class_8, "A", campus=1)
    path = f"/academic-years/{year['id']}/progress"
    assert admin.get(path)["sections"] == 1
    teacher = Setup(org, org.person("teacher", 0, 0))
    shown = teacher.get(path)
    assert (shown["sections"], shown["classes_without_sections"]) == (0, 1)
