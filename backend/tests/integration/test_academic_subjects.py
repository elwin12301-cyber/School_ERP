"""Story 3: subjects, and which of them a class teaches (FR-012, FR-013, FR-021, FR-022)."""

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


def taught(shown):
    return {s["name"]: s["requirement"] for s in shown["subjects"]}


def test_subjects_are_added_together_or_not_at_all(org, admin):
    url = f"/schools/{admin.school_id}/subjects"
    body = {"subjects": [{"name": "Tamil", "code": "TAM"}, {"name": "English"}]}
    added = admin.call("POST", url, body, 201)
    assert [(s["name"], s["code"]) for s in added] == [("Tamil", "TAM"), ("English", None)]
    assert [s["name"] for s in admin.get(url)] == ["English", "Tamil"]
    for clash in ({"name": "English"}, {"name": "Tamizh", "code": "TAM"}):
        body = {"subjects": [{"name": "Science"}, clash]}
        admin.refused("POST", url, body, 409, "name_taken")
    assert len(admin.get(url)) == 2
    assert org.events("subject.created")[0].new_values["reference"] == "TAM"


def test_each_subject_of_a_class_is_compulsory_or_optional(org, admin, year, class_8):
    maths, music = admin.subjects("Mathematics", "Music")
    before = admin.year_class(year, class_8)
    assert (before["version"], before["subjects"]) == (0, [])
    shown = admin.teach(year, class_8, maths, optional=[music])
    assert taught(shown) == {"Mathematics": "compulsory", "Music": "optional"}
    assert shown["version"] == 1
    event = org.events("class_subjects.updated")[0]
    assert event.new_values["class"] == "Class 8"
    assert sorted(event.new_values["added"]) == ["Mathematics", "Music"]


def test_a_class_may_have_no_subjects(admin, year, class_8):
    assert admin.year_class(year, class_8)["subjects"] == []
    listed = admin.get(f"/academic-years/{year['id']}/classes")
    assert [(c["name"], c["version"], c["section_count"]) for c in listed] == [("Class 8", 0, 0)]
    progress = admin.get(f"/academic-years/{year['id']}/progress")
    assert progress["classes_without_subjects"] == 1


def test_an_old_version_is_refused(admin, year, class_8):
    maths, music = admin.subjects("Mathematics", "Music")
    admin.teach(year, class_8, maths)
    url = f"/academic-years/{year['id']}/classes/{class_8['id']}/subjects"
    body = {
        "version": 0,
        "subjects": [{"subject_id": music["id"], "requirement": "optional"}],
    }
    admin.refused("PUT", url, body, 409, "changed")
    assert taught(admin.year_class(year, class_8)) == {"Mathematics": "compulsory"}


def test_an_inactive_subject_is_not_offered_but_stays(admin, year, class_8):
    maths, music = admin.subjects("Mathematics", "Music")
    shown = admin.teach(year, class_8, maths)
    for item in (maths, music):
        admin.call("PATCH", f"/subjects/{item['id']}", {"version": 1, "status": "inactive"})
    url = f"/academic-years/{year['id']}/classes/{class_8['id']}/subjects"
    chosen = [{"subject_id": s["id"], "requirement": "optional"} for s in (maths, music)]
    body = {"version": shown["version"], "subjects": chosen}
    assert admin.refused("PUT", url, body, 422, "invalid") == {"subjects": "unknown"}
    # The one already taught can stay, and can change.
    admin.call("PUT", url, {**body, "subjects": chosen[:1]})
    assert taught(admin.year_class(year, class_8)) == {"Mathematics": "optional"}


def test_a_subject_of_another_school_or_listed_twice_is_refused(org, admin, year, class_8):
    foreign = Setup(org, org.person("school_administrator", 1), 1).subjects("Physics")[0]
    mine = admin.subjects("Physics")[0]
    url = f"/academic-years/{year['id']}/classes/{class_8['id']}/subjects"
    for ids in ([foreign["id"]], [mine["id"], mine["id"]]):
        chosen = [{"subject_id": i, "requirement": "optional"} for i in ids]
        admin.refused("PUT", url, {"version": 0, "subjects": chosen}, 422, "invalid")


def test_a_removed_subject_leaves_its_combinations(org, admin, year, class_8):
    maths, physics, music = admin.subjects("Mathematics", "Physics", "Music")
    shown = admin.teach(year, class_8, maths, physics, music)
    ids = {s["name"]: s["id"] for s in shown["subjects"]}
    url = f"/academic-years/{year['id']}/classes/{class_8['id']}/combinations"
    admin.call(
        "POST",
        url,
        {"name": "Science", "class_subject_ids": [ids["Mathematics"], ids["Physics"]]},
        201,
    )
    admin.call("POST", url, {"name": "Arts", "class_subject_ids": [ids["Music"]]}, 201)
    after = admin.teach(year, class_8, maths)
    left = {c["name"]: (c["status"], c["class_subject_ids"]) for c in after["combinations"]}
    assert left == {"Science": ("active", [ids["Mathematics"]]), "Arts": ("inactive", [])}


def test_a_closed_year_keeps_the_earlier_name(org):
    past = org.academics(status="closed", start=-1)
    owner = Setup(org, org.person("organization_administrator"))
    year = owner.year_around_today()
    item = {"id": str(past.class_id)}
    owner.teach(year, item, {"id": str(past.subject_id)})
    url = f"/subjects/{past.subject_id}"
    owner.call("PATCH", url, {"version": 1, "name": "New name", "code": "NEW"})
    current = owner.year_class(year, item)["subjects"][0]
    assert (current["name"], current["code"]) == ("New name", "NEW")
    earlier = owner.get(f"/academic-years/{past.year_id}/classes/{past.class_id}")
    assert earlier["subjects"][0]["name"].startswith("Subject ")


def test_a_subject_in_use_is_deactivated_instead_of_deleted(org, admin):
    setup = org.academics()
    url = f"/subjects/{setup.subject_id}"
    admin.refused("DELETE", url, None, 409, "in_use")
    admin.call("PATCH", url, {"version": 1, "status": "inactive"})
    unused = admin.subjects("Unused")[0]
    admin.call("DELETE", f"/subjects/{unused['id']}", status=204)
    assert org.events("subject.deleted")[0].old_values["name"] == "Unused"


def test_a_code_can_be_removed(admin):
    item = admin.subjects("Tamil")[0]
    url = f"/subjects/{item['id']}"
    assert admin.call("PATCH", url, {"version": 1, "code": "T"})["code"] == "T"
    assert admin.call("PATCH", url, {"version": 2, "code": None})["code"] is None


def test_closed_years_show_only_the_classes_they_had(org):
    past = org.academics(status="closed")
    owner = Setup(org, org.person("organization_administrator"))
    board = owner.board("NIOS")
    later = owner.classes("Added later", board=board)[0]
    listed = owner.get(f"/academic-years/{past.year_id}/classes")
    assert [c["class_id"] for c in listed] == [str(past.class_id)]
    owner.get(f"/academic-years/{past.year_id}/classes/{later['id']}", 404)
