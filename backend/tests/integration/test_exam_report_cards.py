"""Stories 4 and 8: report cards, result sheets and their file (FR-019, FR-029, FR-030, R14)."""

import io

import openpyxl
import pytest

from tests.attendance_api import Attendance
from tests.exam_api import Exams


@pytest.fixture
def admin(world):
    org = world.org()
    person = Exams(org, org.person("school_administrator", 0))
    person.ready_for_exams("Anu A", "Bala B", "Chitra C")
    person.fill_half()
    return person


@pytest.fixture
def principal(admin):
    person = admin.as_person(admin.org.person("principal", 0))
    person.publish()
    return person


def test_a_card_keeps_what_was_true_that_day(admin, principal):
    card = principal.cards()["Anu A"]
    kid = admin.student(admin.kids["Anu A"])
    content = card["content"]
    assert (content["class_name"], content["section_name"]) == ("Class 8", "A")
    assert content["admission_number"] == kid["admission_number"]
    assert card["revision"] == 1 and card["latest"] and not card["open_correction"]
    body = {"version": kid["version"], "full_name": "Anu Renamed", "reason": "Court order"}
    admin.call("PATCH", f"/students/{kid['id']}", body)
    assert principal.get(f"/report-cards/{card['id']}")["content"]["full_name"] == "Anu A"
    assert [c["id"] for c in principal.get(f"/students/{kid['id']}/report-cards")] == [card["id"]]


def test_the_figures_on_the_card_add_up(principal):
    for card in principal.cards().values():
        for subject in card["content"]["subjects"]:
            parts = [p for e in subject["exams"] for p in e["parts"] if p["state"] != "exempt"]
            whole = sum(p["maximum"] for p in parts)
            if whole:
                share = sum(p["obtained"] or 0 for p in parts) * 100 / whole
                assert abs(subject["percent"] - share) <= 0.5


def test_who_sees_report_cards(admin, principal):
    card = principal.cards()["Anu A"]
    path, kid = f"/report-cards/{card['id']}", f"/students/{admin.id('Anu A')}/report-cards"
    own = admin.teacher()
    assert own.get(path)["id"] == card["id"] and len(own.get(kid)) == 1
    subject = admin.teacher("Maths")
    subject.get(path, 404)
    assert subject.get(kid) == []
    subject.get(f"/sections/{admin.a['id']}/report-cards{admin.period()}", 404)
    admin.as_person(admin.org.person("teacher", 0)).get(path, 404)
    admin.as_person(admin.org.person("principal", 1)).get(path, 404)
    admin.as_person(admin.org.person("accountant", 0)).get(path, 403)


def test_the_result_sheet(admin, principal):
    url = f"/sections/{admin.a['id']}/results{admin.period()}"
    found = principal.get(url)
    science = next(s for s in found["subjects"] if s["name"] == "Science")
    assert (science["average"], science["highest"], science["lowest"]) == (44, 82, 0)
    assert science["passed"] == 2 and science["grades"] == {"A2": 1, "E": 1, "C": 1}
    maths = next(s for s in found["subjects"] if s["name"] == "Maths")
    assert maths["average"] == 56.5  # 75 and 38, without the exempt student

    seen = admin.teacher("Maths").get(url)
    assert [s["name"] for s in seen["subjects"]] == ["Maths"]
    for row in seen["students"]:
        assert [s["name"] for s in row["content"]["subjects"]] == ["Maths"]
        assert row["content"]["percent"] is None and row["content"]["remark"] is None
    principal.get(f"/sections/{admin.b['id']}/results{admin.period()}", 404)


def test_the_file_needs_a_fresh_confirmation(admin, principal):
    url = f"/sections/{admin.a['id']}/results/file{admin.period()}"
    admin.teacher().get(url, 403)
    answer = principal.browser.get(url)
    assert answer.status_code == 200, answer.text
    sheet = openpyxl.load_workbook(io.BytesIO(answer.content)).worksheets[0]
    rows = [[c.value for c in row] for row in sheet.iter_rows()]
    assert rows[0][:3] == ["Roll number", "Name", "Admission number"]
    anu = next(r for r in rows if r[1] == "Anu A")
    assert anu[-3:] == [79, "B1", "Passed"]
    (event,) = admin.org.events("result.downloaded")
    assert event.new_values["rows"] == 3
    admin.org.stale(principal.person)
    assert principal.get(url, 403)["code"] == "reauthentication_required"


def test_attendance_on_the_card(admin):
    office = Attendance(admin.org, admin.person)
    office.a = admin.a
    office.limit(7)
    office.mark(-4, Anu="absent")
    office.mark(-3, Bala="half_day")
    office.mark(-2)
    principal = admin.as_person(admin.org.person("principal", 0))
    admin.fill_annual()
    principal.publish(admin.annual)
    cards = principal.cards(admin.annual)
    anu, bala = (cards[n]["content"]["attendance"] for n in ("Anu A", "Bala B"))
    assert (anu["attended"], anu["held"], anu["percent"]) == (2, 3, 66.6)
    assert (bala["attended"], bala["held"], bala["percent"]) == (2.5, 3, 83.3)
