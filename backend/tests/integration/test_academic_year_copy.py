"""Story 5: next year's setup is copied, not entered again (FR-020)."""

import pytest
from sqlalchemy import text

from erp.core.tenancy import tenant_transaction
from erp.modules.academics import year_copy, years
from tests.academic_api import Setup, day
from tests.integration.test_academic_closed_years import ROWS

EVERYTHING = ["class_subjects", "sections", "teachers"]
COUNTS = ("classes", "class_subjects", "combinations", "sections", "teachers")
NEXT = {"name": "Next year", "starts_on": day(300), "ends_on": day(600)}


@pytest.fixture
def org(world):
    return world.org()


class School(Setup):
    """A current year with two classes, two campuses, and teachers."""

    def __init__(self, org):
        super().__init__(org, org.person("school_administrator", 0))
        self.source = self.year_around_today()
        self.cbse = self.board()
        self.eight, self.nine = self.classes("Class 8", "Class 9")
        self.maths, self.hindi = self.subjects("Mathematics", "Hindi")
        shown = self.teach(self.source, self.eight, self.maths, optional=[self.hindi])
        self.teach(self.source, self.nine, self.hindi)
        self.taught = {s["name"]: s for s in shown["subjects"]}
        self.combine("Both", "Mathematics", "Hindi")
        self.a, self.b = self.sections(self.source, self.eight, "A", "B")
        self.c = self.sections(self.source, self.nine, "A", campus=1)[0]
        self.tara = org.person("teacher", 0, 0, name="Tara Class")
        self.ravi = org.person("teacher", 0, 0, name="Ravi Maths")
        self.assign(self.a, self.tara, day(-50))
        self.assign(self.a, self.ravi, day(-50), self.taught["Mathematics"])

    def combine(self, name, *subjects):
        body = {"name": name, "class_subject_ids": [self.taught[s]["id"] for s in subjects]}
        url = f"/academic-years/{self.source['id']}/classes/{self.eight['id']}/combinations"
        return self.call("POST", url, body, 201)

    def copy(self, *include, source=None, status=200, **changes):
        body = {**NEXT, "include": list(include), **changes}
        year_id = (source or self.source)["id"]
        return self.call("POST", f"/academic-years/{year_id}/copy", body, status)

    def listed(self, year):
        return self.get(f"/academic-years/{year['id']}/sections")

    def teachers(self, section):
        return self.get(f"/sections/{section['id']}/teachers")["assignments"]


@pytest.fixture
def school(org):
    return School(org)


def counts(result):
    return tuple(result[c] for c in COUNTS)


def contents(org):
    """Every academic row of the customer."""
    with tenant_transaction(org.id) as db:
        return {
            table: sorted(str(r) for r in db.execute(text(f"SELECT * FROM {table}")))
            for table in ROWS
        }


def left_out(result):
    return {(x["kind"], x["name"], x["reason"]) for x in result["left_out"]}


@pytest.mark.parametrize(
    ("include", "expected"),
    [
        ([], (2, 0, 0, 0, 0)),
        (["class_subjects"], (2, 3, 1, 0, 0)),
        (["sections"], (2, 0, 0, 3, 0)),
        (["class_subjects", "sections"], (2, 3, 1, 3, 0)),
        (["sections", "teachers"], (2, 0, 0, 3, 1)),  # a subject teacher needs the subject
        (EVERYTHING, (2, 3, 1, 3, 2)),
    ],
)
def test_the_preview_says_exactly_what_is_copied(org, school, include, expected):
    before, events = contents(org), len(org.events())
    preview = school.copy(*include, preview=True)
    assert preview["year"] is None and counts(preview) == expected
    assert contents(org) == before and len(org.events()) == events
    done = school.copy(*include)
    assert done["year"]["status"] == "planned"
    assert {**done, "year": None} == preview
    # The counts are those of the rows, not only of the answer.
    progress = school.get(f"/academic-years/{done['year']['id']}/progress")
    assert (progress["classes"], progress["sections"]) == (expected[0], expected[3])
    after = contents(org)
    tables = (
        "year_classes",
        "class_subjects",
        "subject_combinations",
        "sections",
        "teacher_assignments",
    )
    assert tuple(len(after[t]) - len(before[t]) for t in tables) == expected


def test_the_copy_is_complete(org, school):
    terms = [{"name": "Term 1", "starts_on": day(300), "ends_on": day(400)}]
    year = school.copy(*EVERYTHING, terms=terms)["year"]
    assert [t["name"] for t in year["terms"]] == ["Term 1"]
    eight = school.year_class(year, school.eight)
    assert {(s["name"], s["requirement"]) for s in eight["subjects"]} == {
        ("Mathematics", "compulsory"),
        ("Hindi", "optional"),
    }
    combination = eight["combinations"][0]
    assert combination["name"] == "Both"
    assert set(combination["class_subject_ids"]) == {s["id"] for s in eight["subjects"]}
    copied = {(s["class_name"], s["name"], s["campus_id"]): s for s in school.listed(year)}
    first, second = (str(c) for c in school.campuses[:2])
    assert set(copied) == {
        ("Class 8", "A", first),
        ("Class 8", "B", first),
        ("Class 9", "A", second),
    }
    shown = school.teachers(copied[("Class 8", "A", first)])
    assert {(t["full_name"], t["subject_name"], t["starts_on"], t["ends_on"]) for t in shown} == {
        ("Tara Class", None, NEXT["starts_on"], None),
        ("Ravi Maths", "Mathematics", NEXT["starts_on"], None),
    }


def test_section_details_are_copied(school):
    details = {"version": 1, "capacity": 40, "medium": "Hindi", "room": "12"}
    school.call("PATCH", f"/sections/{school.a['id']}", details)
    year = school.copy("sections")["year"]
    copied = next(s for s in school.listed(year) if s["name"] == "A" and s["capacity"])
    assert (copied["capacity"], copied["medium"], copied["room"]) == (40, "Hindi", "12")


def test_one_event_describes_the_copy(org, school):
    before = len(org.events())
    year = school.copy(*EVERYTHING)["year"]
    events = org.events()
    assert len(events) == before + 1
    event = org.events("academic_year.copied")[0]
    assert str(event.target_id) == year["id"]
    assert event.new_values["from"] == "This year" and event.new_values["name"] == "Next year"
    assert [event.new_values[c] for c in COUNTS] == [2, 3, 1, 3, 2]


def test_changing_the_copy_leaves_the_original(org, school):
    url = f"/academic-years/{school.source['id']}"

    def original():
        listed = school.listed(school.source)
        return [
            school.get(url),
            school.get(f"{url}/classes"),
            listed,
            [school.teachers(s) for s in listed],
        ]

    before = original()
    year = school.copy(*EVERYTHING)["year"]
    assert original() == before
    school.teach(year, school.eight, school.hindi)
    copied = school.listed(year)
    for section in copied:
        school.call("PATCH", f"/sections/{section['id']}", {"version": 1, "name": "Changed 1"})
        for row in school.teachers(section):
            school.call("DELETE", f"/teacher-assignments/{row['id']}", status=204)
        break
    assert original() == before
    school.call("DELETE", f"/academic-years/{year['id']}", status=204)
    assert original() == before


def test_what_is_no_longer_in_use_is_left_out_and_listed(org, school):
    sanskrit = school.subjects("Sanskrit")[0]
    shown = school.teach(
        school.source, school.eight, school.maths, sanskrit, optional=[school.hindi]
    )
    school.taught = {s["name"]: s for s in shown["subjects"]}
    school.combine("Languages", "Sanskrit")
    school.combine("Mixed", "Sanskrit", "Hindi")
    ended = school.assign(school.b, school.ravi, day(-50))
    school.call("POST", f"/teacher-assignments/{ended['id']}/end", {"last_day": day(-10)})
    gone = org.person("teacher", 0, 0, name="Gone Person")
    school.assign(school.b, gone, day(-5))
    ten = school.classes("Class 10", board=school.cbse)[0]
    school.sections(school.source, ten, "A")
    d = school.sections(school.source, school.eight, "D")[0]
    off = {"status": "inactive"}
    school.call("PATCH", f"/sections/{d['id']}", {"version": 1, **off})
    school.call("PATCH", f"/classes/{ten['id']}", {"version": ten["version"], **off})
    school.call("PATCH", f"/subjects/{sanskrit['id']}", {"version": 1, **off})
    with tenant_transaction(org.id) as db:
        db.execute(text("UPDATE users SET status = 'inactive' WHERE id = :i"), {"i": gone.id})
        db.execute(
            text("UPDATE campuses SET status = 'inactive' WHERE id = :i"),
            {"i": school.campuses[1]},
        )
    result = school.copy(*EVERYTHING)
    assert counts(result) == (2, 3, 2, 2, 2)
    assert left_out(result) == {
        ("class", "Class 10", "inactive"),
        ("subject", "Sanskrit", "inactive"),
        ("combination", "Class 8: Languages", "inactive"),
        ("section", "Class 8 D", "inactive"),
        ("section", "Class 9 A", "campus_inactive"),
        ("teacher", "Gone Person", "staff_not_available"),
    }
    assert len(result["left_out"]) == 6
    mixed = next(
        c
        for c in school.year_class(result["year"], school.eight)["combinations"]
        if c["name"] == "Mixed"
    )
    assert len(mixed["class_subject_ids"]) == 1


def test_a_closed_year_is_copied_with_todays_names(school):
    source = school.source
    nxt = school.year("Middle", day(201), day(290))
    school.make_current(nxt, closes=source["id"])
    school.call("PATCH", f"/classes/{school.eight['id']}", {"version": 1, "name": "Grade 8"})
    school.call("PATCH", f"/subjects/{school.maths['id']}", {"version": 1, "name": "Maths"})
    year = school.copy(*EVERYTHING)["year"]
    assert school.year_class(source, school.eight)["name"] == "Class 8"
    copied = school.year_class(year, school.eight)
    assert copied["name"] == "Grade 8"
    assert {s["name"] for s in copied["subjects"]} == {"Maths", "Hindi"}


def test_dates_and_names_follow_the_rules_of_a_new_year(org, school):
    url = f"/academic-years/{school.source['id']}/copy"
    before = contents(org)
    for preview in (True, False):
        body = {**NEXT, "include": [], "preview": preview}
        school.refused("POST", url, {**body, "starts_on": day(100)}, 409, "dates_overlap")
        school.refused("POST", url, {**body, "name": "This year"}, 409, "name_taken")
        fields = school.refused("POST", url, {**body, "include": ["teachers"]}, 422, "invalid")
        assert fields == {"include": "needs_sections"}
    assert contents(org) == before


@pytest.mark.parametrize(
    "step",
    ["_copy_classes", "_copy_subjects", "_copy_combinations", "_copy_sections", "_copy_teachers"],
)
def test_a_failure_at_any_step_saves_nothing(org, school, monkeypatch, step):
    before, events = contents(org), len(org.events())
    real = getattr(year_copy, step)

    def fail(*args):
        real(*args)
        raise RuntimeError("power cut")

    with monkeypatch.context() as patched:
        patched.setattr(year_copy, step, fail)
        school.copy(*EVERYTHING, status=500)
    assert contents(org) == before and len(org.events()) == events
    assert counts(school.copy(*EVERYTHING)) == (2, 3, 1, 3, 2)  # trying again works


def test_a_failure_while_recording_saves_nothing(org, school, monkeypatch):
    before = contents(org)

    def fail(*_, **__):
        raise RuntimeError("power cut")

    monkeypatch.setattr(years, "record", fail)
    school.copy(*EVERYTHING, status=500)
    assert contents(org) == before


def test_sections_and_teachers_need_their_own_permissions(org, school):
    url = f"/academic-years/{school.source['id']}/copy"

    def attempt(codes, include):
        person = org.person(org.custom_role("academic.view", *codes), 0)
        body = {**NEXT, "include": include, "preview": True}
        return person.browser.post(url, json=body).status_code

    manage = "academic.manage"
    assert attempt([], []) == 403
    assert attempt([manage], ["class_subjects"]) == 200
    assert attempt([manage], ["sections"]) == 403
    assert attempt([manage, "section.manage"], ["sections"]) == 200
    assert attempt([manage, "section.manage"], ["sections", "teachers"]) == 403
    everything = [manage, "section.manage", "teaching.view", "teaching.assign"]
    assert attempt(everything, EVERYTHING) == 200
    principal = org.person("principal", 0).browser
    assert principal.post(url, json={**NEXT, "include": []}).status_code == 403
    elsewhere = org.person("school_administrator", 1).browser
    assert elsewhere.post(url, json={**NEXT, "include": []}).status_code == 404
