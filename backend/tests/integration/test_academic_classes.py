"""Story 2: boards and classes (FR-007 to FR-009, FR-021, FR-027)."""

import pytest

from tests.academic_api import Setup


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def admin(org):
    return Setup(org, org.person("school_administrator", 0))


def names(setup):
    return [c["name"] for c in setup.listed_classes()]


def test_suggestions_run_from_nursery_to_class_12(org):
    teacher = Setup(org, org.person("teacher", 0, 0))
    shown = teacher.get("/academic-suggestions")
    assert shown["classes"][0] == "Nursery"
    assert shown["classes"][-1] == "Class 12"
    assert {"CBSE", "NIOS"} <= {b["name"] for b in shown["boards"]}


def test_classes_take_the_only_board_without_asking(org, admin):
    board = admin.board()
    added = admin.classes("Nursery", "LKG", "UKG")
    assert {c["board_id"] for c in added} == {board["id"]}
    assert names(admin) == ["Nursery", "LKG", "UKG"]
    assert [c["position"] for c in added] == [1, 2, 3]
    assert len(org.events("class.created")) == 3


def test_a_class_needs_a_board(admin):
    url = f"/schools/{admin.school_id}/classes"
    body = {"names": ["Class 1"]}
    assert admin.refused("POST", url, body, 422, "invalid") == {"board_id": "required"}
    admin.board()
    admin.board("Cambridge International")
    assert admin.refused("POST", url, body, 422, "invalid") == {"board_id": "required"}


def test_two_boards_can_have_a_class_with_the_same_name(admin):
    cbse, cambridge = admin.board(), admin.board("Cambridge International")
    first = admin.classes("Class 8", board=cbse)[0]
    second = admin.classes("Class 8", board=cambridge)[0]
    assert first["id"] != second["id"]
    shown = [(c["name"], c["board_name"]) for c in admin.listed_classes()]
    assert shown == [("Class 8", "CBSE"), ("Class 8", "Cambridge International")]
    url = f"/schools/{admin.school_id}/classes"
    body = {"names": ["Class 9", "Class 8"], "board_id": cbse["id"]}
    admin.refused("POST", url, body, 409, "name_taken")
    assert len(admin.listed_classes()) == 2  # all or none


def test_a_second_board_later_leaves_existing_classes_alone(admin):
    board = admin.board()
    before = admin.classes("Class 8")
    admin.board("NIOS")
    assert admin.listed_classes() == before
    assert before[0]["board_id"] == board["id"]


def test_a_board_of_another_school_is_refused(org, admin):
    other = Setup(org, org.person("school_administrator", 1), 1)
    foreign = other.board()
    admin.board()
    url = f"/schools/{admin.school_id}/classes"
    body = {"names": ["Class 1"], "board_id": foreign["id"]}
    assert admin.refused("POST", url, body, 422, "invalid") == {"board_id": "unknown"}
    mine = admin.classes("Class 1")[0]
    change = {"version": 1, "board_id": foreign["id"]}
    admin.refused("PATCH", f"/classes/{mine['id']}", change, 422, "invalid")


@pytest.mark.parametrize("status", ["current", "closed", "reopened"])
def test_the_board_is_locked_once_a_class_has_sections(org, status):
    setup = org.academics(status=status)
    owner = Setup(org, org.person("organization_administrator"))
    other = owner.board("NIOS")
    body = {"version": 1, "board_id": other["id"]}
    owner.refused("PATCH", f"/classes/{setup.class_id}", body, 409, "board_locked")


def test_the_board_can_change_before_that(org, admin):
    setup = org.academics(status="planned")
    other = admin.board("NIOS")
    body = {"version": 1, "board_id": other["id"]}
    assert admin.call("PATCH", f"/classes/{setup.class_id}", body)["board_name"] == "NIOS"


def test_a_board_in_use_cannot_be_removed(admin):
    used, unused = admin.board(), admin.board("NIOS")
    admin.classes("Class 1", board=used)
    admin.refused("DELETE", f"/boards/{used['id']}", None, 409, "in_use")
    admin.call("DELETE", f"/boards/{unused['id']}", status=204)
    assert [b["name"] for b in admin.get(f"/schools/{admin.school_id}/boards")] == ["CBSE"]


def test_only_suggested_board_keys_are_accepted(admin):
    url = f"/schools/{admin.school_id}/boards"
    known = admin.get("/academic-suggestions")["boards"][0]
    body = {"name": "Our name for it", "board_key": known["key"]}
    assert admin.call("POST", url, body, 201)["board_key"] == known["key"]
    body = {"name": "Other", "board_key": "invented"}
    assert admin.refused("POST", url, body, 422, "invalid") == {"board_key": "unknown"}


def test_the_order_includes_every_class(org, admin):
    admin.board()
    one, two, three = (c["id"] for c in admin.classes("A", "B", "C"))
    url = f"/schools/{admin.school_id}/classes/order"
    admin.call("PUT", url, {"class_ids": [three, one, two]})
    assert names(admin) == ["C", "A", "B"]
    admin.refused("PUT", url, {"class_ids": [three, one]}, 409, "changed")
    assert org.events("class.reordered")[0].new_values["classes"] == ["C", "A", "B"]


def test_a_class_in_use_is_deactivated_instead_of_deleted(org, admin):
    setup = org.academics()
    url = f"/classes/{setup.class_id}"
    admin.refused("DELETE", url, None, 409, "in_use")
    changed = admin.call("PATCH", url, {"version": 1, "status": "inactive"})
    assert changed["status"] == "inactive"
    # It stays where it was used, and is not offered for new sections.
    body = {
        "class_id": str(setup.class_id),
        "campus_id": str(setup.campus_id),
        "sections": [{"name": "B"}],
    }
    path = f"/academic-years/{setup.year_id}/sections"
    assert admin.refused("POST", path, body, 422, "invalid") == {"class_id": "unknown"}
    assert len(admin.get(path)) == 1


def test_an_unused_class_is_deleted(org, admin):
    admin.board()
    item = admin.classes("Class 1")[0]
    year = admin.year()
    # A class that lost its last section leaves nothing behind that blocks it.
    section = admin.sections(year, item, "A")[0]
    admin.call("DELETE", f"/sections/{section['id']}", status=204)
    admin.call("DELETE", f"/classes/{item['id']}", status=204)
    assert admin.listed_classes() == []
    assert org.events("class.deleted")[0].old_values["name"] == "Class 1"


def test_a_principal_can_look_but_not_change(org, admin):
    admin.board()
    admin.classes("Class 1")
    principal = Setup(org, org.person("principal", 0))
    assert names(principal) == ["Class 1"]
    principal.classes("Class 2", status=403)
