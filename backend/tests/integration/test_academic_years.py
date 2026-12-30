"""Story 1: creating, changing and deleting years and terms (FR-001, FR-003)."""

import pytest

from tests.academic_api import TERMS, Setup, day


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def admin(org):
    return Setup(org, org.person("school_administrator", 0))


def test_a_year_with_terms_is_created_as_planned(org, admin):
    year = admin.year(terms=reversed(TERMS))
    assert (year["status"], year["version"], year["ended"]) == ("planned", 1, False)
    assert [t["name"] for t in year["terms"]] == ["Term 1", "Term 2"]
    assert admin.get(f"/academic-years/{year['id']}") == year
    event = org.events("academic_year.created")[0]
    assert event.new_values["name"] == "2026-27"
    assert len(event.new_values["terms"]) == 2
    assert event.school_id == admin.school_id


def test_everyone_at_the_school_sees_the_years_newest_first(org, admin):
    admin.year()
    admin.year("2027-28", "2027-06-01", "2028-03-31")
    teacher = Setup(org, org.person("teacher", 0, 1))
    assert [y["name"] for y in teacher.years()] == ["2027-28", "2026-27"]
    elsewhere = Setup(org, org.person("teacher", 1))
    elsewhere.school_id = admin.school_id
    elsewhere.get(f"/schools/{admin.school_id}/academic-years", 404)


def test_a_campus_role_cannot_change_what_the_school_shares(org):
    role = org.custom_role("academic.view", "academic.manage")
    person = Setup(org, org.person(role, 0, 0))
    assert person.years() == []
    person.year(status=403)


def test_overlapping_years_are_refused_by_name(admin):
    admin.year()
    for start, end in (("2027-03-31", "2028-03-31"), ("2025-06-01", "2026-06-01")):
        body = {"name": "Other", "starts_on": start, "ends_on": end}
        url = f"/schools/{admin.school_id}/academic-years"
        assert admin.refused("POST", url, body, 409, "dates_overlap") == {"item": "2026-27"}
    admin.year("Before", "2025-06-01", "2026-05-31")


def test_the_same_dates_are_allowed_at_another_school(org, admin):
    admin.year()
    Setup(org, org.person("school_administrator", 1), 1).year()


@pytest.mark.parametrize(
    ("body", "fields"),
    [
        ({"ends_on": "2026-06-01"}, {"ends_on": "before_start"}),
        ({"ends_on": "2027-12-01"}, {"ends_on": "too_long"}),
        (
            {"terms": [{"name": "T", "starts_on": "2026-05-31", "ends_on": "2026-09-01"}]},
            {"terms": "outside_year", "item": "T"},
        ),
        (
            {"terms": [{"name": "T", "starts_on": "2026-09-01", "ends_on": "2026-09-01"}]},
            {"terms": "before_start", "item": "T"},
        ),
        ({"terms": [TERMS[0], {**TERMS[1], "name": "term 1"}]}, None),
    ],
)
def test_wrong_dates_are_refused_with_the_reason(admin, body, fields):
    base = {"name": "2026-27", "starts_on": "2026-06-01", "ends_on": "2027-03-31"}
    url = f"/schools/{admin.school_id}/academic-years"
    shown = admin.refused("POST", url, {**base, **body}, 422, "invalid")
    assert shown == (fields or {"terms": "same_name", "item": "term 1"})
    assert admin.years() == []


def test_the_longest_year_is_18_months(admin):
    admin.year(ends_on="2027-11-30")


def test_overlapping_terms_are_refused_by_name(admin):
    overlapping = [TERMS[0], {**TERMS[1], "starts_on": "2026-09-30"}]
    body = {
        "name": "2026-27",
        "starts_on": "2026-06-01",
        "ends_on": "2027-03-31",
        "terms": overlapping,
    }
    url = f"/schools/{admin.school_id}/academic-years"
    assert admin.refused("POST", url, body, 409, "dates_overlap") == {"item": "Term 1"}


def test_a_name_is_used_once(admin):
    admin.year()
    body = {"name": "2026-27", "starts_on": "2027-06-01", "ends_on": "2028-03-31"}
    url = f"/schools/{admin.school_id}/academic-years"
    admin.refused("POST", url, body, 409, "name_taken")


def test_terms_are_changed_added_and_removed_together(org, admin):
    year = admin.year(terms=TERMS)
    first, second = year["terms"]
    # The two terms exchange names, which no moment in between may refuse.
    terms = [
        {**first, "name": "Term 2"},
        {**second, "name": "Term 1", "ends_on": "2026-12-20"},
        {"name": "Term 3", "starts_on": "2027-01-04", "ends_on": "2027-03-31"},
    ]
    url = f"/academic-years/{year['id']}"
    changed = admin.call("PATCH", url, {"version": 1, "terms": terms})
    assert changed["version"] == 2
    assert [t["name"] for t in changed["terms"]] == ["Term 2", "Term 1", "Term 3"]
    assert [t["id"] for t in changed["terms"][:2]] == [first["id"], second["id"]]
    fewer = admin.call("PATCH", url, {"version": 2, "terms": [changed["terms"][0]]})
    assert [t["id"] for t in fewer["terms"]] == [first["id"]]
    # Leaving terms out of the request leaves them as they are.
    renamed = admin.call("PATCH", url, {"version": 3, "name": "Year 2026"})
    assert [t["id"] for t in renamed["terms"]] == [first["id"]]
    assert len(org.events("academic_year.updated")) == 3


def test_a_term_of_another_year_is_refused(admin):
    year = admin.year(terms=TERMS)
    other = admin.year("2027-28", "2027-06-01", "2028-03-31")
    foreign = {**year["terms"][0], "starts_on": "2027-06-01", "ends_on": "2027-09-01"}
    body = {"version": 1, "terms": [foreign]}
    fields = admin.refused("PATCH", f"/academic-years/{other['id']}", body, 422, "invalid")
    assert fields == {"terms": "unknown"}


def test_new_dates_may_not_leave_a_term_or_teacher_outside(org, admin):
    year = admin.year(terms=TERMS)
    url = f"/academic-years/{year['id']}"
    body = {"version": 1, "ends_on": "2027-03-01"}
    assert admin.refused("PATCH", url, body, 422, "invalid")["terms"] == "outside_year"

    setup = org.academics(1)
    other = Setup(org, org.person("school_administrator", 1), 1)
    url = f"/academic-years/{setup.year_id}"
    body = {"version": 1, "starts_on": day(-60), "terms": []}
    assert other.refused("PATCH", url, body, 422, "invalid") == {"starts_on": "assignments_outside"}


def test_only_a_planned_year_is_deleted_and_with_its_setup(org, admin):
    setup = org.academics(0, status="planned")
    owner = Setup(org, org.person("organization_administrator"))
    owner.call("DELETE", f"/academic-years/{setup.year_id}", status=204)
    assert owner.years() == []
    assert org.events("academic_year.deleted")[0].old_values["name"].startswith("Year")
    current = org.academics(0)
    owner.refused("DELETE", f"/academic-years/{current.year_id}", None, 409, "status_conflict")


def test_the_current_term_and_the_end_of_the_year(admin, time):
    terms = [
        {"name": "One", "starts_on": day(-10), "ends_on": day(10)},
        {"name": "Two", "starts_on": day(15), "ends_on": day(40)},
    ]
    year = admin.make_current(admin.year("Y", day(-10), day(40), terms))
    url = f"/academic-years/{year['id']}"
    assert year["current_term_id"] == year["terms"][0]["id"]
    time.forward(days=12)
    # Sessions end with time, so the person signs in again.
    admin.browser = admin.org.person("school_administrator", 0).browser
    assert admin.get(url)["current_term_id"] is None  # between terms
    time.forward(days=30)
    admin.browser = admin.org.person("school_administrator", 0).browser
    shown = admin.get(url)
    assert (shown["ended"], shown["status"]) == (True, "current")


def test_progress_counts_what_exists(org, admin):
    year = admin.year()
    empty = admin.get(f"/academic-years/{year['id']}/progress")
    assert {empty[k] for k in ("boards", "classes", "subjects", "sections")} == {0}
    setup = org.academics(1)
    other = Setup(org, org.person("school_administrator", 1), 1)
    shown = other.get(f"/academic-years/{setup.year_id}/progress")
    assert (shown["boards"], shown["classes"], shown["subjects"], shown["sections"]) == (1, 1, 1, 1)
    assert (shown["classes_without_sections"], shown["classes_without_subjects"]) == (0, 0)
    teacher = Setup(org, org.person("teacher", 1), 1)
    hidden = teacher.get(f"/academic-years/{setup.year_id}/progress")
    assert hidden["sections_without_class_teacher"] is None


def test_nothing_changes_at_a_suspended_school(org, admin, world):
    year = admin.year()
    owner = Setup(org, org.person("organization_administrator"))
    platform = world.platform_admin().browser
    url = f"/platform/organizations/{org.id}/schools/{admin.school_id}/suspend"
    assert platform.post(url, json={"reason": "unpaid"}).status_code in (200, 204)
    body = {"version": 1, "name": "New"}
    owner.refused("PATCH", f"/academic-years/{year['id']}", body, 409, "school_suspended")
    assert len(owner.years()) == 1
