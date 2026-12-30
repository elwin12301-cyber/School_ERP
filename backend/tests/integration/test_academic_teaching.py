"""Story 4: class teachers, subject teachers, history and gaps (FR-015, FR-019)."""

import pytest

from tests.academic_api import Setup, day


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def principal(org):
    return Setup(org, org.person("principal", 0))


@pytest.fixture
def school(org):
    """A current year with one class, two subjects and sections A and B."""
    admin = Setup(org, org.person("school_administrator", 0))
    admin.board()
    year = admin.year_around_today()
    item = admin.classes("Class 8")[0]
    shown = admin.teach(year, item, *admin.subjects("English", "Mathematics"))
    sections = admin.sections(year, item, "A", "B")
    return admin, year, item, shown["subjects"], sections


def teachers(setup, section):
    return setup.get(f"/sections/{section['id']}/teachers")


def test_a_class_teacher_is_responsible_from_the_chosen_date(org, principal, school):
    section = school[4][0]
    asha = org.person("teacher", 0, name="Asha")
    before = teachers(principal, section)
    assert before["needs_class_teacher"] is True
    made = principal.assign(section, asha, day())
    assert (made["full_name"], made["class_subject_id"], made["effective"]) == ("Asha", None, True)
    after = teachers(principal, section)
    assert after["needs_class_teacher"] is False
    assert after["assignments"] == [made]
    event = org.events("teaching.assigned")[0]
    assert event.new_values["person"] == "Asha"
    assert (event.new_values["class"], event.new_values["section"]) == ("Class 8", "A")
    assert (event.target_id, event.campus_id) == (asha.id, principal.campuses[0])


def test_a_later_class_teacher_ends_the_first_the_day_before(org, principal, school, time):
    section = school[4][0]
    first, second = org.person("teacher", 0, name="First"), org.person("teacher", 0, name="Second")
    principal.assign(section, first, day(-10))
    principal.assign(section, second, day(5))
    shown = {a["full_name"]: a for a in teachers(principal, section)["assignments"]}
    assert shown["First"]["ends_on"] == day(4)
    assert (shown["First"]["effective"], shown["Second"]["effective"]) == (True, False)
    assert org.events("teaching.ended")[0].new_values["ends_on"] == day(4)
    time.forward(days=5)
    later = Setup(org, org.person("principal", 0))
    shown = {a["full_name"]: a["effective"] for a in teachers(later, section)["assignments"]}
    assert shown == {"First": False, "Second": True}


def test_two_class_teachers_never_overlap(org, principal, school):
    section = school[4][0]
    first, second = org.person("teacher", 0, name="First"), org.person("teacher", 0)
    principal.assign(section, first, day(5))
    url = f"/sections/{section['id']}/teachers"
    for start in (day(5), day(1)):
        body = {"user_id": str(second.id), "starts_on": start}
        fields = principal.refused("POST", url, body, 409, "dates_overlap")
        assert fields == {"item": "First"}
    assert len(teachers(principal, section)["assignments"]) == 1


def test_subjects_can_be_shared_and_a_teacher_can_have_several(org, principal, school):
    _, _, _, (english, maths), (a, b) = school
    first, second = org.person("teacher", 0, name="First"), org.person("teacher", 0)
    principal.assign(a, first, day(), english)
    principal.assign(a, second, day(), english)
    principal.assign(a, first, day(), maths)
    principal.assign(b, first, day(), english)
    body = {"user_id": str(first.id), "starts_on": day(3), "class_subject_id": english["id"]}
    url = f"/sections/{a['id']}/teachers"
    assert principal.refused("POST", url, body, 409, "dates_overlap") == {"item": "First"}
    assert len(teachers(principal, a)["assignments"]) == 3


def test_ending_an_assignment(org, principal, school):
    _, _, _, (english, _), (section, _) = school
    made = principal.assign(section, org.person("teacher", 0), day(-10), english)
    url = f"/teacher-assignments/{made['id']}/end"
    refused = principal.refused("POST", url, {"last_day": day(-11)}, 422, "invalid")
    assert refused == {"last_day": "before_first"}
    refused = principal.refused("POST", url, {"last_day": day(300)}, 422, "invalid")
    assert refused == {"last_day": "outside_dates"}
    ended = principal.call("POST", url, {"last_day": day(-1)})
    assert (ended["ends_on"], ended["effective"]) == (day(-1), False)
    shown = teachers(principal, section)
    assert len(shown["assignments"]) == 1
    assert "English" in [s["name"] for s in shown["subjects_without_teacher"]]


def test_only_work_that_has_not_started_is_deleted(org, principal, school):
    section = school[4][0]
    started = principal.assign(section, org.person("teacher", 0), day())
    url = f"/teacher-assignments/{started['id']}"
    principal.refused("DELETE", url, None, 409, "status_conflict")
    planned = principal.assign(section, org.person("teacher", 0), day(3))
    principal.call("DELETE", f"/teacher-assignments/{planned['id']}", status=204)
    assert [a["id"] for a in teachers(principal, section)["assignments"]] == [started["id"]]
    assert len(org.events("teaching.removed")) == 1


def test_gaps_are_shown_for_the_section_and_counted_for_the_year(org, principal, school):
    admin, year, _, (english, maths), (a, b) = school
    progress = f"/academic-years/{year['id']}/progress"

    def gaps():
        shown = admin.get(progress)
        return shown["sections_without_class_teacher"], shown["subjects_without_teacher"]

    assert gaps() == (2, 4)
    person = org.person("teacher", 0)
    principal.assign(a, person, day())
    principal.assign(a, person, day(), english)
    assert gaps() == (1, 3)
    listed = admin.get(progress)["sections_needing_teachers"]
    assert [(g["section_name"], g["needs_class_teacher"]) for g in listed] == [
        ("A", False),
        ("B", True),
    ]
    assert [g["subjects_without_teacher"] for g in listed] == [1, 2]
    shown = teachers(principal, a)
    assert [s["id"] for s in shown["subjects_without_teacher"]] == [maths["id"]]
    admin.call("PATCH", f"/sections/{b['id']}", {"version": 1, "status": "inactive"})
    assert gaps() == (0, 1)


def test_a_planned_year_shows_gaps_for_its_first_day(org, principal, school):
    admin, _, item, _, _ = school
    later = admin.year("Next", day(201), day(500))
    section = admin.sections(later, item, "A")[0]
    assert teachers(principal, section)["needs_class_teacher"] is True
    principal.assign(section, org.person("teacher", 0), day(201))
    shown = teachers(principal, section)
    assert shown["needs_class_teacher"] is False
    assert shown["assignments"][0]["effective"] is False


def test_wrong_dates_subjects_and_sections_are_refused(org, principal, school):
    admin, year, _, (english, _), (a, b) = school
    person = org.person("teacher", 0)
    url = f"/sections/{a['id']}/teachers"
    body = {"user_id": str(person.id), "starts_on": day(-101)}
    fields = principal.refused("POST", url, body, 422, "invalid")
    assert fields == {"starts_on": "outside_dates"}
    other = admin.classes("Class 9")[0]
    foreign = admin.teach(year, other, {"id": english["subject_id"]})["subjects"][0]
    body = {"user_id": str(person.id), "starts_on": day(), "class_subject_id": foreign["id"]}
    fields = principal.refused("POST", url, body, 422, "invalid")
    assert fields == {"class_subject_id": "unknown"}
    admin.call("PATCH", f"/sections/{b['id']}", {"version": 1, "status": "inactive"})
    body = {"user_id": str(person.id), "starts_on": day()}
    principal.refused("POST", f"/sections/{b['id']}/teachers", body, 409, "status_conflict")


def test_choosing_from_staff_who_can_teach_there(org, principal):
    here = org.person("teacher", 0, 0, name="Banu Here")
    org.person("teacher", 0, 1, name="Banu Elsewhere")
    org.person("teacher", 1, name="Banu Far")
    org.person("teacher", 0, 0, name="Banu Gone", status="inactive")
    everywhere = org.person("teacher", name="Chitra 100%")
    url = f"/campuses/{principal.campuses[0]}/assignable-staff"
    found = principal.get(f"{url}?q=banu")
    assert found == [{"id": str(here.id), "full_name": "Banu Here", "username": here.username}]
    assert [p["id"] for p in principal.get(f"{url}?q=100%25")] == [str(everywhere.id)]
    assert principal.get(f"{url}?q=%25%25") == []
    names = [p["full_name"] for p in principal.get(url)]
    assert names == sorted(names)
