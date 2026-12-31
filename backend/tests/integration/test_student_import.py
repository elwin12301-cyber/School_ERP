"""Story 4: loading students from a file (FR-022 to FR-024, SC-007)."""

import zipfile
from datetime import date
from io import BytesIO

import openpyxl
import pytest
from sqlalchemy import text

from erp.adapters import spreadsheet
from erp.core.errors import AppError
from erp.core.settings import get_settings
from erp.core.tenancy import tenant_transaction
from erp.modules.students import imports
from tests.student_api import Records, sheet

HEAD = [
    "Student name",
    "Date of birth",
    "Gender",
    "Admission number",
    "Joining date",
    "Class",
    "Section",
    "Roll number",
    "Guardian 1 name",
    "Guardian 1 relationship",
    "Guardian 1 phone",
]


def line(name, born="2015-06-21", number=None, phone="9876543210", roll=None, **change):
    row = [name, born, "Female", number, "2024-04-01", "Class 8", "A", roll]
    row += ["Meena Kumar", "Mother", phone]
    for column, value in change.items():
        row[int(column[1:])] = value
    return row


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def admin(org):
    person = Records(org, org.person("school_administrator", 0))
    person.year, person.item, person.section = person.ready("A")
    return person


def load(admin, *rows, data=None, status=201):
    url = f"/campuses/{admin.campuses[0]}/student-imports"
    data = data or sheet(HEAD, *rows)
    row = admin.upload(url, data, "a.xlsx", status, year_id=admin.year["id"])
    if status != 201:
        return row
    admin.org.world.work()
    return admin.get(f"/student-imports/{row['id']}")


def confirm(admin, row, status=200, **extra):
    body = {"version": row["version"], "separate": [], **extra}
    admin.call("POST", f"/student-imports/{row['id']}/confirm", body, status)
    admin.org.world.work()
    return admin.get(f"/student-imports/{row['id']}")


def rows_of(org, *tables):
    with tenant_transaction(org.id) as db:
        return [db.scalar(text(f"SELECT count(*) FROM {t}")) for t in tables]


def files(org):
    return list((get_settings().upload_dir / str(org.id) / "import").glob("*"))


def test_every_problem_is_listed_and_nothing_is_saved(org, admin):
    found = load(
        admin,
        line("Good Child", number="7"),
        line("Bad Date", born="someday"),
        line("Bad Phone", phone="12"),
        line("Bad Class", _5="Class 99"),
        line("Bad Section", _6="Z"),
        line("Same Number", born="2014-01-01", number="7"),
        line("", born="2014-01-01"),
        line("Two Rolls", born="2013-01-01", roll=5),
        line("Two Rolls B", born="2013-01-02", roll=5),
    )
    assert found["status"] == "problems"
    shown = {(p["row"], p["column"], p["code"]) for p in found["problems"]}
    assert {
        (3, "Date of birth", "invalid_date"),
        (4, "Guardian 1 phone", "invalid_phone"),
        (5, "Class", "unknown"),
        (6, "Section", "unknown"),
        (2, "Admission number", "listed_twice"),
        (7, "Admission number", "listed_twice"),
        (8, "Student name", "required"),
        (9, "Roll number", "listed_twice"),
        (10, "Roll number", "listed_twice"),
    } == shown
    assert rows_of(org, "students", "guardians", "enrolments") == [0, 0, 0]
    confirm(admin, found, 409)


def test_a_correct_file_is_saved_once_and_deleted(org, admin):
    existing = admin.add("Old Child", born_on="2010-01-01", admission_number="55")
    rows = [
        line("கவிதா குமார்", born=date(2015, 6, 21), number="00123"),
        line("Arjun Kumar", born="05/01/2017", number=88),
        line("No Phone", phone=None, born="2016-02-02"),
        line("Old Child", born="2010-01-01"),
        line("New Name", number="55"),
    ]
    found = load(admin, *rows)
    assert found["status"] == "ready" and found["left_out"] == [5, 6]
    assert (found["students"], found["guardians"], found["places"]) == (3, 2, 3)
    (match,) = found["shared_guardians"]
    assert match["rows"] == [2, 3] and match["existing"]  # also the mother of Old Child
    assert rows_of(org, "students") == [1] and len(files(org)) == 1
    done = confirm(admin, found)
    assert done["status"] == "saved" and done["shared_guardians"] == []
    assert files(org) == []
    confirm(admin, done, 409)
    numbers = {s["full_name"]: s["admission_number"] for s in admin.search()}
    assert numbers["கவிதா குமார்"] == "00123" and numbers["Arjun Kumar"] == "88"
    assert rows_of(org, "students", "guardians", "enrolments") == [4, 2, 3]
    assert admin.names(incomplete=True) == ["No Phone"]
    assert admin.student(existing)["version"] == existing["version"]
    again = load(admin, *rows)
    assert again["status"] == "problems" and again["problems"][0]["code"] == "no_new_students"
    assert len(org.events("student.created")) == 4
    assert org.events("student_import.saved")[0].new_values["students"] == 3


def test_proposed_matches_can_be_refused(org, admin):
    found = load(admin, line("Kavya Kumar"), line("Arjun Kumar", born="2017-01-05"))
    key = found["shared_guardians"][0]["key"]
    confirm(admin, found, separate=[key])
    assert rows_of(org, "guardians") == [2]


def test_a_failure_while_saving_leaves_nothing(org, admin, monkeypatch, time):
    found = load(admin, line("Kavya Kumar"), line("Arjun Kumar", born="2017-01-05"))
    real, calls = imports._Writer.flush, []

    def fail(self):
        real(self)
        calls.append(1)
        raise RuntimeError("the worker stopped")

    monkeypatch.setattr(imports._Writer, "flush", fail)
    assert confirm(admin, found)["status"] == "saving"
    assert rows_of(org, "students", "guardians", "admissions", "enrolments") == [0, 0, 0, 0]
    assert rows_of(org, "admission_numbers") == [0]
    monkeypatch.setattr(imports._Writer, "flush", real)
    with tenant_transaction(org.id) as db:
        db.execute(text("UPDATE jobs SET run_after = now() WHERE status = 'queued'"))
        db.execute(
            text("UPDATE jobs SET run_after = now() + interval '1 day' WHERE kind LIKE 'expire%'")
        )
    org.world.work()  # the queue tries again by itself
    assert admin.get(f"/student-imports/{found['id']}")["status"] == "saved"
    assert rows_of(org, "students") == [2] and calls == [1]


def test_repeated_failure_is_reported_and_the_file_deleted(org, admin, monkeypatch):
    found = load(admin, line("Kavya Kumar"))

    def fail(self):
        raise RuntimeError

    monkeypatch.setattr(imports._Writer, "flush", fail)
    confirm(admin, found)
    for _ in range(5):
        with tenant_transaction(org.id) as db:
            db.execute(text("UPDATE jobs SET run_after = now() WHERE kind = 'save_student_import'"))
        org.world.work()
    assert admin.get(f"/student-imports/{found['id']}")["status"] == "failed"
    assert files(org) == [] and rows_of(org, "students") == [0]


def test_what_changed_since_the_check_is_noticed(org, admin):
    found = load(admin, line("Kavya Kumar", roll=4))
    admin.add("Kavya Kumar")
    done = confirm(admin, found)
    assert done["status"] == "problems" and rows_of(org, "students") == [1]


def test_a_permission_lost_meanwhile_stops_the_import(org, admin):
    found = load(admin, line("Kavya Kumar"))
    body = {"version": found["version"], "separate": []}
    admin.call("POST", f"/student-imports/{found['id']}/confirm", body)
    with tenant_transaction(org.id) as db:
        db.execute(text("DELETE FROM role_assignments WHERE user_id = :u"), {"u": admin.person.id})
    org.world.work()
    assert rows_of(org, "students") == [0] and files(org) == []


def test_files_and_details_are_gone_after_a_day_or_when_cancelled(org, admin):
    left = load(admin, line("Kavya Kumar"))
    cancelled = load(admin, line("Kavya Kumar"))
    admin.call("POST", f"/student-imports/{cancelled['id']}/cancel", status=204)
    org.world.work()
    assert len(files(org)) == 1
    with tenant_transaction(org.id) as db:
        after = text("SELECT min(run_after - created_at) FROM jobs WHERE kind LIKE 'expire%'")
        assert 23.9 < db.scalar(after).total_seconds() / 3600 < 24.1
        db.execute(text("UPDATE jobs SET run_after = now() WHERE kind LIKE 'expire%'"))
    org.world.work()
    shown = admin.get(f"/student-imports/{left['id']}")
    assert shown["status"] == "expired" and files(org) == [] and not shown["shared_guardians"]


def test_the_template_offers_only_what_is_turned_on(org, admin):
    url = f"/campuses/{admin.campuses[0]}/student-imports/template"

    def headings(person):
        book = openpyxl.load_workbook(BytesIO(person.browser.get(url).content))
        return [c.value for c in book.worksheets[0][1]]

    assert "PEN" not in headings(admin)
    settings = f"/schools/{admin.school_id}/student-settings"
    admin.call("PATCH", settings, {"version": 0, "pen": True})
    assert "PEN" in headings(admin)
    clerk = Records(org, org.person(org.custom_role("student.view", "student.import"), 0))
    assert "PEN" not in headings(clerk)
    found = load(admin, data=sheet([*HEAD, "PEN"], [*line("Kavya Kumar"), "PEN-9"]))
    confirm(admin, found)
    child = admin.search()[0]
    assert admin.get(f"/students/{child['id']}/restricted")["pen"] == "PEN-9"


def test_dangerous_files_are_refused(admin, monkeypatch):
    def reason(data):
        return load(admin, data=data, status=422)["fields"]["file"]

    assert reason(b"name,date\n") == "not_a_spreadsheet"
    packed = BytesIO()
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("xl/workbook.xml", b"0" * (51 * 1024 * 1024))
    assert reason(packed.getvalue()) == "too_large"
    found = load(admin, line("=1+1"))
    assert found["problems"] == [{"row": 0, "column": None, "code": "formulas"}]
    with pytest.raises(AppError):
        spreadsheet.read(sheet(*([["x"]] * 12)), 10)
    source = zipfile.ZipFile(BytesIO(sheet(HEAD, line("Kavya Kumar"))))
    entity = BytesIO()
    with zipfile.ZipFile(entity, "w") as archive:
        for item in source.infolist():
            data = source.read(item)
            if item.filename == "xl/worksheets/sheet1.xml":
                start = data.index(b"<worksheet")
                data = b'<!DOCTYPE a [<!ENTITY e "x">]>' + data[start:]
            archive.writestr(item.filename, data)
    with pytest.raises(AppError):
        spreadsheet.read(entity.getvalue(), 10)
