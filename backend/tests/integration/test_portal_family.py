"""Story 2: how the child is doing (FR-008 to FR-012)."""

import io

import pytest

from erp.core import clock
from tests.attendance_api import Attendance
from tests.exam_api import Exams, day
from tests.portal_api import Portal


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def admin(org):
    return Exams(org, org.person("school_administrator", 0))


@pytest.fixture
def principal(admin):
    """Publishes. The plan, marks and students are ready."""
    admin.ready_for_exams("Anu A", "Bala B", "Chitra C")
    admin.fill_half()
    return admin.as_person(admin.org.person("principal", 0))


@pytest.fixture
def office(admin):
    found = Portal(admin.org, admin.person)
    found.notice()
    return found


def publish(person, release_at=None, status=201):
    digest = person.preview()["digest"]
    body = {"kind": "exam", "period_id": person.half["id"], "digest": digest}
    body |= {"release_at": release_at} if release_at else {}
    return person.keyed(f"/sections/{person.a['id']}/publications", body, status)


def test_two_children_side_by_side(admin, principal, office):
    anu, bala = admin.kids["Anu A"], admin.kids["Bala B"]
    parent = office.student(anu)["contacts"]["guardians"][0]["guardian"]["id"]
    link = {"relationship": "mother", "guardian_id": parent}
    office.call("POST", f"/students/{bala['id']}/guardians", link, 201)
    family = office.family(anu, name="Meena Kumar")
    rows = [r for r in office.listed(bala) if r["guardian_id"] == parent]
    office.call("PUT", office.url(rows[0]), {"version": 0, "fees": False})
    assert family.names() == ["Anu A", "Bala B"]
    (one, two) = family.home()["children"]
    assert set(one) == {
        "student_id", "full_name", "school_name", "class_name", "section_name", "photo", "fees",
        "access_until",
    }  # fmt: skip
    assert (one["class_name"], one["section_name"]) == ("Class 8", "A")
    seen = family.child(anu)
    assert seen["due"] == 0 and seen["newest_result"] is None and seen["leave_waiting"] == 0
    assert family.child(bala)["due"] is None and not two["fees"]


def test_attendance_matches_what_staff_see(admin, office):
    admin.ready_for_exams("Anu A", "Bala B", plan=False)
    staff = Attendance(admin.org, admin.person)
    staff.a, staff.kids, staff.year_ = admin.a, admin.kids, admin.year_
    staff.limit(7)
    teacher = staff.class_teacher()
    teacher.mark(-3, Anu="late")
    teacher.mark(-2, Anu="absent")
    off = {"kind": "holiday", "name": "Private festival", "starts_on": day(-4), "ends_on": day(-4)}
    staff.call("POST", staff.days_url("calendar-days"), off, 201)
    family = office.family(admin.kids["Anu A"])
    days = {}
    for month in {day(-4)[:7], day()[:7]}:
        answer = family.child(admin.kids["Anu A"], f"/attendance?month={month}")
        assert answer["month"] == month
        days |= {d["on"]: d["status"] for d in answer["days"]}
        percent = answer["percent"]
    assert days[day(-4)] == "day_off" and days[day(-3)] == "late" and days[day(-2)] == "absent"
    assert days[day(-1)] == "not_recorded"
    assert day(1) not in days
    assert percent == staff.total("Anu A")[2] == 50.0
    shown = family.child(admin.kids["Anu A"])
    assert shown["today"] is None and shown["attendance_percent"] == 50.0
    teacher.mark(0)
    assert family.child(admin.kids["Anu A"])["today"] == "present"
    family.child(admin.kids["Anu A"], "/attendance?month=2027-13", 422)
    assert "festival" not in str(answer)


def test_only_published_results(admin, principal, office):
    anu = admin.kids["Anu A"]
    family = office.family(anu)
    assert family.child(anu, "/results") == []
    teacher_card = publish(principal) and principal.cards()["Anu A"]
    (result,) = family.child(anu, "/results")
    assert set(result) == {"report_card_id", "year_name", "period_name", "issued_at", "revised"}
    assert result["period_name"] == "Half-yearly" and not result["revised"]
    url = f"/results/{result['report_card_id']}"
    card = family.child(anu, url)
    own = teacher_card["content"]
    assert card["content"]["percent"] == own["percent"] and card["content"]["full_name"] == "Anu A"
    assert card["content"]["rank"] is None and card["content"]["subjects"] == own["subjects"]
    assert family.child(anu)["newest_result"] == result
    # The card of a classmate is not found, also with a valid number.
    other = principal.cards()["Bala B"]["id"]
    family.child(anu, f"/results/{other}", 404)
    family.child(anu, f"/results/{other}/file", 404)


def test_what_the_school_does_not_print_is_not_sent(admin, principal, office):
    url = f"/schools/{admin.school_id}/exam-settings"
    found = admin.get(url)
    shown = {**found["card"], "marks": False, "remarks": False, "attendance": False}
    admin.call("PATCH", url, {"version": found["version"], "card": shown})
    remark = {"student_id": admin.id("Anu A"), "version": 0, "remark": "A private remark"}
    given = {"kind": "exam", "period_id": admin.half["id"], "students": [remark]}
    admin.call("PUT", f"/sections/{admin.a['id']}/assessments", given)
    publish(principal)
    anu = admin.kids["Anu A"]
    family = office.family(anu)
    (result,) = family.child(anu, "/results")
    card = family.child(anu, f"/results/{result['report_card_id']}")["content"]
    assert card["percent"] is None and card["remark"] is None and card["attendance"] is None
    assert all(s["exams"] == [] and s["percent"] is None for s in card["subjects"])
    assert "private remark" not in str(card) and card["grade"]


def test_results_with_a_later_time(time, admin, principal, office):
    anu = admin.kids["Anu A"]
    family = office.family(anu)
    at = (clock.now().replace(microsecond=0)).isoformat()
    principal.preview()
    assert publish(principal, at, 422)["fields"] == {"release_at": "in_past"}
    later = day(2) + "T04:30:00+00:00"
    found = publish(principal, later)
    url = f"/publications/{found['id']}/release"
    release = principal.get(url)
    assert release["release_at"].startswith(day(2)) and release["version"] == 1
    card = principal.cards()["Anu A"]["id"]
    assert family.child(anu, "/results") == [] and family.child(anu)["newest_result"] is None
    family.child(anu, f"/results/{card}", 404)
    sooner = {"version": 1, "release_at": day(1) + "T04:30:00+00:00"}
    admin.call("PUT", url, sooner, 403)  # may see it, but not publish
    principal.refused("PUT", url, {**sooner, "version": 7}, 409, "changed")
    principal.call("PUT", url, {**sooner, "release_at": day(-1) + "T04:30:00+00:00"}, 422)
    principal.call("PUT", url, sooner)
    time.forward(days=2)
    family.sign_in()
    assert [r["report_card_id"] for r in family.child(anu, "/results")] == [card]
    again = org_person(admin)
    again.refused("PUT", url, {"version": 2, "release_at": None}, 409, "release_passed")
    (event,) = admin.org.events("result.release_changed")
    assert event.new_values["period"] == "Half-yearly"


def org_person(admin):
    """Signed in again, after time has moved."""
    return admin.as_person(admin.org.person("principal", 0))


def test_showing_results_at_once(admin, principal, office):
    anu = admin.kids["Anu A"]
    family = office.family(anu)
    found = publish(principal, day(2) + "T04:30:00+00:00")
    url = f"/publications/{found['id']}/release"
    assert principal.call("PUT", url, {"version": 1, "release_at": None})["version"] == 2
    assert len(family.child(anu, "/results")) == 1
    principal.refused("PUT", url, {"version": 2, "release_at": None}, 409, "release_passed")
    plain = principal.get(f"/publications/{publish_second(admin, principal)['id']}/release")
    assert plain == {"publication_id": plain["publication_id"], "release_at": None, "version": 0}


def publish_second(admin, principal):
    admin.fill_annual()
    digest = principal.preview(admin.annual)["digest"]
    body = {"kind": "exam", "period_id": admin.annual["id"], "digest": digest}
    return principal.keyed(f"/sections/{admin.a['id']}/publications", body)


def test_a_corrected_card_replaces_the_earlier_one(admin, principal, office):
    publish(principal)
    anu = admin.kids["Anu A"]
    family = office.family(anu)
    (first,) = family.child(anu, "/results")
    subject = principal.cards()["Anu A"]["content"]["subjects"][1]
    part = subject["exams"][0]["parts"][0]["part_id"]
    teacher = admin.teacher("Science")
    asked = teacher.correct(
        principal.cards()["Anu A"], kind="mark", part_id=part, state="mark", value=8600
    )
    principal.decide(asked)
    (now,) = family.child(anu, "/results")
    assert now["revised"] and now["report_card_id"] != first["report_card_id"]
    family.child(anu, f"/results/{first['report_card_id']}", 404)
    card = family.child(anu, f"/results/{now['report_card_id']}")
    assert card["revised"] and "Counted wrongly" not in str(card)


def test_a_card_as_a_file(admin, principal, office):
    publish(principal)
    anu = admin.kids["Anu A"]
    family = office.family(anu)
    (result,) = family.child(anu, "/results")
    url = f"/family/children/{anu['id']}/results/{result['report_card_id']}/file"
    one, two = family.browser.get(url), family.browser.get(url)
    assert one.headers["content-type"] == "application/pdf"
    assert "attachment" in one.headers["content-disposition"]
    assert one.content[:5] == b"%PDF-" and one.content == two.content
    assert len(admin.org.events("report_card.downloaded")) == 2


def test_papers_that_the_child_takes(admin, office):
    admin.ready_for_exams("Anu A", "Bala B")
    papers = [
        {"class_subject_id": admin.subject[name], "on": day(on), "starts_at": "09:00",
         "ends_at": "10:00", "room": "Hall 1"}
        for name, on in (("Science", 3), ("Maths", 1), ("Art", 2), ("Art", -2))
    ]  # fmt: skip
    url = f"/exams/{admin.annual['id']}/timetable/{admin.item['id']}"
    admin.call("PUT", url, {"version": 0, "papers": papers})
    anu = admin.kids["Anu A"]
    family = office.family(anu)
    shown = family.child(anu, "/exam-papers")
    assert [p["subject_name"] for p in shown] == ["Maths", "Science"]
    assert shown[0]["room"] == "Hall 1" and family.child(anu)["next_paper"] == shown[0]


def test_the_photograph(admin, office):
    from PIL import Image

    admin.ready_for_exams("Anu A", plan=False)
    anu = admin.kids["Anu A"]
    family = office.family(anu)
    family.child(anu, "/photo", 404)
    data = io.BytesIO()
    Image.new("RGB", (300, 300), "navy").save(data, "PNG")
    admin.upload(f"/students/{anu['id']}/photo", data.getvalue(), "a.png", 200)
    answer = family.browser.get(f"/family/children/{anu['id']}/photo")
    assert answer.status_code == 200 and answer.headers["content-type"] == "image/webp"
