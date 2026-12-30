"""Story 3: subject combinations of one class in one year (FR-014)."""

import pytest

from tests.academic_api import Setup


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def admin(org):
    return Setup(org, org.person("school_administrator", 0))


@pytest.fixture
def setup(admin):
    admin.board()
    year = admin.year()
    eleven, twelve = admin.classes("Class 11", "Class 12")
    subjects = admin.subjects("Physics", "Mathematics", "Biology")
    shown = admin.teach(year, eleven, optional=subjects)
    other = admin.teach(year, twelve, optional=subjects)
    return year, eleven, twelve, shown, other


def url(year, item):
    return f"/academic-years/{year['id']}/classes/{item['id']}/combinations"


def ids(shown, *names):
    return [s["id"] for s in shown["subjects"] if s["name"] in names]


def test_a_combination_belongs_to_one_class_and_year(org, admin, setup):
    year, eleven, twelve, shown, _ = setup
    body = {
        "name": "Science with Mathematics",
        "class_subject_ids": ids(shown, "Physics", "Mathematics"),
    }
    made = admin.call("POST", url(year, eleven), body, 201)
    assert (made["status"], made["version"]) == ("active", 1)
    listed = admin.year_class(year, eleven)["combinations"]
    assert [c["id"] for c in listed] == [made["id"]]
    assert set(listed[0]["class_subject_ids"]) == set(body["class_subject_ids"])
    assert admin.year_class(year, twelve)["combinations"] == []
    later = admin.year("2027-28", "2027-06-01", "2028-03-31")
    assert admin.year_class(later, eleven)["combinations"] == []
    event = org.events("combination.created")[0]
    assert sorted(event.new_values["subjects"]) == ["Mathematics", "Physics"]


def test_only_subjects_of_the_class_are_accepted(admin, setup):
    year, eleven, _, shown, other = setup
    for chosen in (ids(other, "Physics"), [year["id"]]):
        body = {"name": "Mixed", "class_subject_ids": chosen}
        fields = admin.refused("POST", url(year, eleven), body, 422, "invalid")
        assert fields == {"class_subject_ids": "unknown"}
    empty = {"name": "Empty", "class_subject_ids": []}
    admin.refused("POST", url(year, eleven), empty, 422, "invalid")
    good = {"name": "Good", "class_subject_ids": ids(shown, "Physics")}
    made = admin.call("POST", url(year, eleven), good, 201)
    change = {"version": 1, "class_subject_ids": ids(other, "Physics")}
    admin.refused("PATCH", f"/combinations/{made['id']}", change, 422, "invalid")


def test_changing_and_deleting(org, admin, setup):
    year, eleven, _, shown, _ = setup
    body = {"name": "Science", "class_subject_ids": ids(shown, "Physics", "Mathematics")}
    made = admin.call("POST", url(year, eleven), body, 201)
    admin.refused("POST", url(year, eleven), body, 409, "name_taken")
    path = f"/combinations/{made['id']}"
    wanted = ids(shown, "Physics", "Biology")
    change = {"version": 1, "name": "Medical", "class_subject_ids": wanted}
    changed = admin.call("PATCH", path, change)
    assert (changed["name"], changed["version"]) == ("Medical", 2)
    assert set(changed["class_subject_ids"]) == set(wanted)
    assert admin.call("PATCH", path, {"version": 2, "status": "inactive"})["status"] == "inactive"
    admin.call("DELETE", path, status=204)
    assert admin.year_class(year, eleven)["combinations"] == []
    assert len(org.events("combination.updated")) == 2
    assert len(org.events("combination.deleted")) == 1


def test_a_combination_without_subjects_stays_inactive(admin, setup):
    year, eleven, _, shown, _ = setup
    body = {"name": "Physics only", "class_subject_ids": ids(shown, "Physics")}
    made = admin.call("POST", url(year, eleven), body, 201)
    admin.teach(year, eleven)
    listed = admin.year_class(year, eleven)["combinations"][0]
    assert (listed["status"], listed["version"]) == ("inactive", 2)
    change = {"version": 2, "status": "active"}
    fields = admin.refused("PATCH", f"/combinations/{made['id']}", change, 422, "invalid")
    assert fields == {"class_subject_ids": "required"}
