"""Names in open years follow changes. Past years keep theirs (FR-022, FR-026, R1)."""

import pytest

from tests.academic_api import Setup


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def owner(org):
    return Setup(org, org.person("organization_administrator"))


def section_of(owner, year):
    return owner.get(f"/academic-years/{year['id']}/sections")[0]


def test_renaming_reaches_planned_and_current_years_only(owner):
    owner.board()
    item = owner.classes("Class 8")[0]
    ranges = [(f"Y{y}", f"{y}-06-01", f"{y + 1}-03-31") for y in range(2023, 2027)]
    closed, reopened, current, planned = (owner.year(*r) for r in ranges)
    for year in (closed, reopened, current, planned):
        owner.sections(year, item, "A")
    owner.make_current(closed)
    owner.make_current(reopened, closed["id"])
    owner.make_current(current, reopened["id"])
    path = f"/academic-years/{reopened['id']}"
    owner.call("POST", f"{path}/reopen", {"reason": "Correction"})

    owner.call("PATCH", f"/classes/{item['id']}", {"version": 1, "name": "Grade 8"})
    board = owner.get(f"/schools/{owner.school_id}/boards")[0]
    owner.call("PATCH", f"/boards/{board['id']}", {"version": 1, "name": "Central Board"})
    for year, expected in (
        (closed, ("Class 8", "CBSE")),
        (reopened, ("Class 8", "CBSE")),
        (current, ("Grade 8", "Central Board")),
        (planned, ("Grade 8", "Central Board")),
    ):
        shown = section_of(owner, year)
        assert (shown["class_name"], shown["board_name"]) == expected, year["name"]

    # A reopened year that becomes current again follows today's names from then on.
    again = owner.get(path)
    owner.make_current(again, current["id"])
    assert section_of(owner, reopened)["class_name"] == "Grade 8"
    assert section_of(owner, closed)["class_name"] == "Class 8"


@pytest.mark.parametrize("name", ["எட்டாம் வகுப்பு", "कक्षा आठ", "آٹھویں جماعت"])
def test_names_keep_any_indian_script(owner, name):
    owner.board(name)
    item = owner.classes(name)[0]
    year = owner.year(name)
    section = owner.sections(year, item, name)[0]
    assert section["class_name"] == section["name"] == section["board_name"] == name
    assert owner.years()[0]["name"] == name
