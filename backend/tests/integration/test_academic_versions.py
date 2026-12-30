"""Two people edit the same item: the second is told, and nothing is overwritten (research R4)."""

import pytest

from tests.academic_api import Setup

YEAR = "/academic-years/{year_id}"
ITEMS = {
    "year": ("PATCH", YEAR, YEAR, {"name": "{name}"}),
    "board": (
        "PATCH",
        "/boards/{board_id}",
        "/schools/{school_id}/boards",
        {"name": "{name}"},
    ),
    "class": (
        "PATCH",
        "/classes/{class_id}",
        "/schools/{school_id}/classes",
        {"name": "{name}"},
    ),
    "subject": (
        "PATCH",
        "/subjects/{subject_id}",
        "/schools/{school_id}/subjects",
        {"name": "{name}"},
    ),
    "combination": (
        "PATCH",
        "/combinations/{combination_id}",
        YEAR + "/classes/{class_id}",
        {"name": "{name}"},
    ),
    "section": (
        "PATCH",
        "/sections/{section_id}",
        "/sections/{section_id}",
        {"name": "{name}"},
    ),
}


@pytest.fixture
def org(world):
    return world.org()


def people(org):
    return [Setup(org, org.person("school_administrator", 0)) for _ in range(2)]


@pytest.mark.parametrize("item", ITEMS)
def test_the_second_save_is_refused_and_keeps_the_first(org, item):
    own = org.academics()
    ids = {f"{n}_id": getattr(own, f"{n}_id") for n in ("school", "year", "board", "class")}
    ids |= {f"{n}_id": getattr(own, f"{n}_id") for n in ("subject", "combination", "section")}
    method, path, shown_at, body = ITEMS[item]
    path, shown_at = path.format(**ids), shown_at.format(**ids)
    first, second = people(org)

    def change(name, version):
        return {**{k: v.format(name=name) for k, v in body.items()}, "version": version}

    saved = first.call(method, path, change("From the first", 1))
    assert saved["version"] == 2
    second.refused(method, path, change("From the second", 1), 409, "changed")
    shown = str(second.get(shown_at))
    assert "From the first" in shown and "From the second" not in shown
    # Having seen the newer values, the second person may replace them.
    assert second.call(method, path, change("From the second", 2))["version"] == 3
    assert "From the second" in str(first.get(shown_at))


def test_the_subjects_of_a_class(org):
    own = org.academics()
    url = f"/academic-years/{own.year_id}/classes/{own.class_id}"
    first, second = people(org)
    chosen = [{"subject_id": str(own.subject_id), "requirement": "optional"}]
    first.call("PUT", f"{url}/subjects", {"version": 1, "subjects": chosen})
    second.refused("PUT", f"{url}/subjects", {"version": 1, "subjects": []}, 409, "changed")
    shown = second.get(url)
    assert [s["requirement"] for s in shown["subjects"]] == ["optional"]
    second.call("PUT", f"{url}/subjects", {"version": shown["version"], "subjects": []})


def test_making_a_year_current_from_an_old_screen(org):
    first, second = people(org)
    year = first.year()
    first.call("PATCH", f"/academic-years/{year['id']}", {"version": 1, "name": "Renamed"})
    second.make_current(year, status=409)
    assert second.years()[0]["status"] == "planned"
