"""Story 3 and 4: previews, copying to other classes, and affected teachers (FR-013, R8)."""

import pytest

from tests.academic_api import Setup, day
from tests.isolation.test_all_operations import state


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def admin(org):
    return Setup(org, org.person("school_administrator", 0))


@pytest.fixture
def setup(admin):
    """A current year with three classes and three subjects."""
    admin.board()
    return (
        admin.year_around_today(),
        admin.classes("Class 8", "Class 9", "Class 10"),
        admin.subjects("English", "Mathematics", "Music"),
    )


def subjects_url(year, item):
    return f"/academic-years/{year['id']}/classes/{item['id']}/subjects"


def taught(admin, year, item):
    return {s["name"]: s["requirement"] for s in admin.year_class(year, item)["subjects"]}


def test_a_preview_saves_nothing_and_equals_the_result(org, admin, setup):
    year, (first, *_), (english, maths, music) = setup
    admin.teach(year, first, english, maths)
    body = {
        "version": 1,
        "subjects": [
            {"subject_id": maths["id"], "requirement": "optional"},
            {"subject_id": music["id"], "requirement": "optional"},
        ],
    }
    before, events = state(org), len(org.events())
    preview = admin.call("PUT", subjects_url(year, first), {**body, "preview": True})
    assert state(org) == before
    assert len(org.events()) == events
    change = preview["changes"][0]
    assert (preview["saved"], change["class_name"]) == (False, "Class 8")
    assert (change["added"], change["removed"], change["changed"]) == (
        ["Music"],
        ["English"],
        ["Mathematics"],
    )
    saved = admin.call("PUT", subjects_url(year, first), body)
    assert saved == {**preview, "saved": True}
    assert taught(admin, year, first) == {"Mathematics": "optional", "Music": "optional"}


def test_saving_without_a_change_records_nothing(org, admin, setup):
    year, (first, *_), (english, *_) = setup
    admin.teach(year, first, english)
    events = len(org.events("class_subjects.updated"))
    admin.teach(year, first, english)
    assert len(org.events("class_subjects.updated")) == events


def test_copying_to_other_classes(admin, setup):
    year, (first, second, third), (english, maths, music) = setup
    admin.teach(year, first, english, optional=[maths])
    admin.teach(year, second, music)
    url = f"{subjects_url(year, first)}/copy"
    body = {"class_ids": [second["id"], third["id"]]}
    preview = admin.call("POST", url, {**body, "preview": True})
    assert taught(admin, year, third) == {}
    assert [(c["class_name"], c["added"], c["removed"]) for c in preview["changes"]] == [
        ("Class 9", ["English", "Mathematics"], ["Music"]),
        ("Class 10", ["English", "Mathematics"], []),
    ]
    assert admin.call("POST", url, body) == {**preview, "saved": True}
    expected = {"English": "compulsory", "Mathematics": "optional"}
    assert taught(admin, year, second) == taught(admin, year, third) == expected


def test_a_copy_changes_all_the_classes_or_none(org, admin, setup):
    year, (first, second, third), (english, *_) = setup
    admin.teach(year, first, english)
    url = f"{subjects_url(year, first)}/copy"
    admin.call("PATCH", f"/classes/{third['id']}", {"version": 1, "status": "inactive"})
    body = {"class_ids": [second["id"], third["id"]]}
    assert admin.refused("POST", url, body, 422, "invalid") == {"class_ids": "unknown"}
    assert taught(admin, year, second) == {}
    itself = {"class_ids": [first["id"]]}
    admin.refused("POST", url, itself, 422, "invalid")


def test_two_boards_with_one_class_name_have_separate_subjects(admin, setup):
    year, (first, *_), (english, maths, _) = setup
    other = admin.classes("Class 8", board=admin.board("Cambridge International"))[0]
    admin.teach(year, first, english)
    admin.teach(year, other, maths)
    assert taught(admin, year, first) == {"English": "compulsory"}
    assert taught(admin, year, other) == {"Mathematics": "compulsory"}


def test_removing_a_taught_subject_names_and_ends_its_teachers(org, admin, setup):
    year, (first, *_), (english, maths, _) = setup
    shown = admin.teach(year, first, english, maths)
    by_name = {s["name"]: s for s in shown["subjects"]}
    section = admin.sections(year, first, "A")[0]
    working = org.person("teacher", 0, name="Working")
    coming = org.person("teacher", 0, name="Coming")
    admin.assign(section, working, day(-10), by_name["English"])
    admin.assign(section, coming, day(10), by_name["English"])
    admin.assign(section, working, day(-10), by_name["Mathematics"])

    body = {
        "version": admin.year_class(year, first)["version"],
        "subjects": [{"subject_id": maths["id"], "requirement": "compulsory"}],
    }
    before = state(org)
    preview = admin.call("PUT", subjects_url(year, first), {**body, "preview": True})
    assert state(org) == before
    affected = preview["changes"][0]["affected_teachers"]
    assert affected == [
        {"full_name": name, "section_name": "A", "subject_name": "English"}
        for name in ("Coming", "Working")
    ]
    assert admin.call("PUT", subjects_url(year, first), body) == {**preview, "saved": True}
    left = admin.get(f"/sections/{section['id']}/teachers")["assignments"]
    # The past stays in the history, and work that never started is removed.
    assert {(a["subject_name"], a["full_name"], a["ends_on"]) for a in left} == {
        ("English", "Working", day(-1)),
        ("Mathematics", "Working", None),
    }
    assert org.events("teaching.ended")[0].new_values["person"] == "Working"
    assert org.events("teaching.removed")[0].old_values["subject"] == "English"

    # Teaching the subject again starts clean, with the history kept.
    again = admin.teach(year, first, english, maths)
    assert by_name["English"]["id"] in [s["id"] for s in again["subjects"]]
    gaps = admin.get(f"/sections/{section['id']}/teachers")["subjects_without_teacher"]
    assert [g["name"] for g in gaps] == ["English"]
