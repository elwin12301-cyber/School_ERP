"""Story 3: who sees which students, and which of their details (FR-017 to FR-021, SC-003)."""

import io

import openpyxl
import pytest

from tests.academic_api import day
from tests.student_api import Records, guardian

WANTED = {"birthday", "personal", "contacts", "restricted", "documents"}
ROLES = {
    "organization_administrator": WANTED,
    "school_administrator": WANTED,
    "principal": WANTED,
    "accountant": {"contacts"},
    "teacher": None,
    "transport_staff": None,
    "librarian": None,
    "other_staff": None,
}


@pytest.fixture
def org(world):
    return world.org()


@pytest.mark.parametrize("role", ROLES)
def test_every_role_and_every_kind_of_detail(org, role):
    setup = org.academics()
    child = org.student(setup)
    person = Records(org, org.person(role, None if role == "organization_administrator" else 0))
    url, sees = f"/students/{child.student}", ROLES[role]
    documents = f"{url}/documents"
    if sees is None:
        for path in (url, documents, f"{url}/restricted", f"{url}/consents"):
            assert person.browser.get(path).status_code in (403, 404)
        found = person.browser.post("/students/search", json={})
        assert found.status_code == 403 or found.json()["items"] == []
        return
    shown = person.get(url)
    listed = person.search(text="private")[0]
    assert shown["full_name"] == "Private Child"
    assert (
        (shown["birthday"] == "06-21") == ("birthday" in sees) == (listed["birthday"] is not None)
    )
    assert (shown["personal"] is not None) == ("personal" in sees)
    assert (shown["contacts"] is not None) == ("contacts" in sees)
    assert (listed["main_contact"] is not None) == ("contacts" in sees)
    assert bool(shown["admissions"]) == bool(shown["places"]) == ("personal" in sees)
    allowed = 200 if "restricted" in sees else 403
    assert person.browser.get(f"{url}/restricted").status_code == allowed
    assert person.browser.get(documents).status_code == allowed
    changing = role in ("organization_administrator", "school_administrator")
    answer = person.browser.patch(url, json={"version": 1, "address": "New"})
    assert (answer.status_code == 200) == changing


def test_teachers_see_only_their_own_students(org):
    admin = Records(org, org.person("school_administrator", 0))
    year, item, a, b = admin.ready("A", "B")
    english, music = admin.subjects("English", "Music")
    taught = admin.teach(year, item, english, optional=(music,))
    ids = {s["name"]: {"id": s["id"]} for s in taught["subjects"]}
    kavya, arjun = admin.add(section_id=a["id"]), admin.add("Arjun Rao", section_id=a["id"])
    other = admin.add("Other Section", section_id=b["id"])
    choice = {"version": 0, "class_subject_ids": [ids["Music"]["id"]]}
    admin.call("PUT", f"/enrolments/{kavya['place']['id']}/choices", choice)

    def teacher(subject=None, start=-10, section=a):
        person = org.person("teacher", 0)
        work = admin.assign(section, person, day(start), subject)
        return Records(org, person), work

    subject, _ = teacher(ids["English"])
    assert subject.names() == ["Arjun Rao", "Kavya Kumar"] == subject.listed(a)
    seen = subject.student(kavya)
    assert seen["birthday"] == "06-21" and seen["contacts"] is None and seen["personal"] is None
    assert seen["can"] == [] and subject.search(text="kavya")[0]["main_contact"] is None
    assert subject.search(text="98765") == []  # a hidden phone number cannot be guessed either
    subject.student(other, 404)
    subject.get(f"/sections/{b['id']}/students", 404)
    subject.get(f"/sections/{a['id']}/students?on={day(-3)}", 404)

    optional, _ = teacher(ids["Music"])
    assert optional.names() == ["Kavya Kumar"] == optional.listed(a)
    optional.student(arjun, 404)

    own, work = teacher()
    contacts = own.student(kavya)["contacts"]
    assert contacts["guardians"][0]["guardian"]["phone"] == "+919876543210"
    for path in ("restricted", "documents"):
        assert own.browser.get(f"/students/{kavya['id']}/{path}").status_code == 403
    admin.call("POST", f"/teacher-assignments/{work['id']}/end", {"last_day": day(-1)})
    own.student(kavya, 404)
    assert own.names() == []

    coming, _ = teacher(ids["English"], start=3)
    assert coming.names() == []


def test_campuses_and_scopes(org):
    admin = Records(org, org.person("school_administrator", 0))
    here, there = admin.add("Here Child"), admin.add("There Child", campus=1)
    keeper = Records(org, org.person("principal", 0, 1))
    assert keeper.names() == ["There Child"]
    keeper.student(here, 404)
    keeper.student(there)
    other = Records(org, org.person("school_administrator", 1), school=1)
    assert other.names() == [] and other.student(here, 404)


def test_search_in_any_script_and_by_number_and_guardian(org):
    admin = Records(org, org.person("school_administrator", 0))
    names = ("கவிதா குமார்", "मीरा शर्मा", "فاطمہ خان", "100% _Name")
    for i, name in enumerate(names):
        phone = f"98765000{i:02}"
        admin.add(name, admission_number=f"N-{i}", guardians=[guardian(f"Parent {i}", phone)])
    assert admin.names(text="குமார்") == [names[0]]
    assert admin.names(text="शर्मा") == [names[1]]
    assert admin.names(text="خان") == [names[2]]
    assert admin.names(text="0%") == [names[3]]
    assert admin.names(text="n-2") == [names[2]]
    assert admin.names(text="parent 1") == admin.names(text="65000 01") == [names[1]]
    first = admin.call("POST", "/students/search", {"limit": 3})
    rest = admin.call("POST", "/students/search", {"limit": 3, "cursor": first["next_cursor"]})
    both = [x["full_name"] for x in first["items"] + rest["items"]]
    assert len(both) == 4 == len(set(both)) and rest["next_cursor"] is None


def test_filters(org):
    admin = Records(org, org.person("school_administrator", 0))
    year, item, a = admin.ready("A")
    admin.add("Placed Child", section_id=a["id"])
    admin.add("Loose Child")
    admin.add("Coming Child", joined_on=day(20))
    assert admin.names(class_id=item["id"]) == admin.names(section_id=a["id"]) == ["Placed Child"]
    assert admin.names(year_id=year["id"], without_place=True, status="present") == ["Loose Child"]
    assert admin.names(status="upcoming") == ["Coming Child"]


def test_reporting_details_are_offered_one_by_one_and_viewing_is_recorded(org):
    admin = Records(org, org.person("school_administrator", 0))
    student = admin.add()
    url, settings = f"/students/{student['id']}/restricted", f"/schools/{admin.school_id}"
    assert admin.get(url)["offered"] == []
    admin.call("PUT", url, {"version": 0, "pen": "123"}, 422)
    admin.call("PATCH", f"{settings}/student-settings", {"version": 0, "pen": True})
    admin.call("PUT", url, {"version": 0, "apaar_id": "9"}, 422)
    admin.call("PUT", url, {"version": 0, "pen": "123", "contact_note": "Not the uncle"})
    before = len(org.events("student.restricted_viewed"))
    shown = admin.get(url)
    assert shown["offered"] == ["pen"] and shown["pen"] == "123" and shown["apaar_id"] is None
    assert len(org.events("student.restricted_viewed")) == before + 1
    admin.call("PATCH", f"{settings}/student-settings", {"version": 1, "pen": False})
    assert admin.get(url)["pen"] is None
    admin.call("PATCH", f"{settings}/student-settings", {"version": 2, "pen": True})
    assert admin.get(url)["pen"] == "123"  # hidden, not deleted


def test_the_history_hides_what_its_reader_may_not_see(org):
    admin = Records(org, org.person("school_administrator", 0))
    student = admin.add()
    note = {"version": 0, "contact_note": "Not the uncle"}
    admin.call("PUT", f"/students/{student['id']}/restricted", note)
    reader = Records(org, org.person(org.custom_role("audit.view"), 0))
    shown = reader.browser.get(f"/audit-events?target_id={student['id']}").text
    for private in ("Kavya", "Meena", "98765", "uncle", "2015"):
        assert private not in shown
    events = reader.get(f"/audit-events?target_id={student['id']}")["items"]
    changed = next(e for e in events if e["action"] == "student.restricted_updated")
    assert changed["hidden_fields"] == ["contact_note", "person"]
    full = admin.browser.get(f"/audit-events?target_id={student['id']}").text
    assert "Not the uncle" in full and "Kavya" in full


def test_downloads(org):
    admin = Records(org, org.person("school_administrator", 0))
    admin.add("=cmd() Child", admission_number="007")
    asked = {"filter": {}, "columns": ["admission_number", "born_on", "guardians"]}
    answer = admin.browser.post("/students/export", json=asked)
    assert answer.status_code == 200 and "attachment" in answer.headers["content-disposition"]
    rows = list(openpyxl.load_workbook(io.BytesIO(answer.content)).active.iter_rows())
    assert rows[1][0].value == "=cmd() Child" and rows[1][0].data_type == "s"
    assert rows[1][1].value == "007" and "Meena Kumar" in rows[1][3].value
    event = org.events("student_export.downloaded")[-1]
    assert event.new_values["students"] == 1 and event.new_values["columns"] == asked["columns"]
    codes = ("student.view", "student.view_all", "student.export")
    clerk = Records(org, org.person(org.custom_role(*codes), 0))
    clerk.call("POST", "/students/export", asked, 422)
    clerk.browser.post("/students/export", json={**asked, "columns": ["admission_number"]})
    org.stale(admin.person)
    admin.refused("POST", "/students/export", asked, 403, "reauthentication_required")
