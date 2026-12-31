"""Story 6: leaving, readmission, transfer and certificates (FR-027 to FR-029, FR-037)."""

import pytest

from tests.student_api import Records, day


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def admin(org):
    return Records(org, org.person("school_administrator", 0))


def leave(admin, student, last=-1, status=200):
    admission = student["admissions"][0]
    body = {"version": admission["version"], "last_day": day(last), "reason": "moved_away"}
    return admin.call("POST", f"/admissions/{admission['id']}/leaving", body, status)


def test_leaving_and_coming_back(admin):
    _, _, a = admin.ready("A")
    child = admin.add(section_id=a["id"])
    leave(admin, child)
    assert admin.listed(a) == [] and admin.listed(a, -1) == ["Kavya Kumar"]
    assert admin.names(status="former") == ["Kavya Kumar"] and admin.names(status="present") == []
    enrol = {"student_ids": [child["id"]], "starts_on": day()}
    admin.refused("POST", f"/sections/{a['id']}/students", enrol, 409, "not_present")
    back = {"campus_id": str(admin.campuses[0]), "joined_on": day()}
    url = f"/students/{child['id']}/admissions"
    admin.call("POST", url, {**back, "joined_on": day(-1)}, 422)
    again = admin.call("POST", url, back, 201)
    assert again["admission_number"] == "0002" and len(again["admissions"]) == 2
    assert again["status"] == "present" and len(again["places"]) == 1


def test_a_leaving_recorded_by_mistake(admin):
    _, _, a = admin.ready("A")
    child = admin.add(section_id=a["id"])
    row = leave(admin, child, 5)
    assert admin.listed(a, 6) == [] and admin.student(child)["status"] == "present"
    body = {"version": row["version"], "reason": "Wrong student"}
    admin.call("POST", f"/admissions/{row['id']}/leaving/cancel", body)
    assert admin.listed(a, 6) == ["Kavya Kumar"]


def test_leaving_on_the_last_day_is_possible_after_the_year_closed(org, admin):
    year, _, a = admin.ready("A")
    child = admin.add(section_id=a["id"])
    following = admin.year("Next", day(201), day(500))
    making = {"version": 1, "closes_year_id": year["id"], "undecided_students": 1}
    url = f"/academic-years/{following['id']}/make-current"
    admin.call("POST", url, making)
    admission = child["admissions"][0]
    body = {"version": 1, "reason": "completed", "last_day": day(100)}
    leaving = f"/admissions/{admission['id']}/leaving"
    admin.refused("POST", leaving, body, 409, "year_closed")
    admin.call("POST", leaving, {**body, "last_day": day(200)})


def test_moving_to_another_campus_keeps_the_number(org, admin):
    year, item, a = admin.ready("A")
    (there,) = admin.sections(year, item, "B", campus=1)
    child = admin.add(section_id=a["id"])
    url = f"/enrolments/{child['place']['id']}/move"
    ahead = {"version": 1, "section_id": there["id"], "starts_on": day(5)}
    admin.call("POST", url, ahead, 422)
    one_campus = Records(org, org.person("school_administrator", 0, 0))
    now = {**ahead, "starts_on": day()}
    assert one_campus.browser.post(url, json=now).status_code in (403, 404)
    admin.call("POST", url, now)
    shown = admin.student(child)
    assert shown["admission_number"] == child["admission_number"]
    assert admin.search()[0]["campus_id"] == str(admin.campuses[1])


def test_the_earlier_school_learns_nothing_new(org, admin):
    owner = Records(org, org.person("organization_administrator"))
    _, _, a = admin.ready("A")
    child = admin.add(address="Old Road", section_id=a["id"])
    note = {"version": 0, "contact_note": "Old note"}
    admin.call("PUT", f"/students/{child['id']}/restricted", note)
    other = org.schools[1]
    body = {
        "version": 1,
        "last_day": day(-3),
        "joined_on": day(-1),
        "campus_id": str(other.campuses[0]),
    }
    url = f"/students/{child['id']}/transfer"
    admin.call("POST", url, body, 422)  # the other school is unknown to this administrator
    owner.call("POST", url, {**body, "joined_on": day(3)}, 422)
    moved = owner.call("POST", url, body)
    assert len(moved["admissions"]) == 2 and moved["admission_number"] == "0001"
    changed = {
        "version": moved["version"],
        "full_name": "Secret Name",
        "address": "Secret Road",
        "reason": "New papers",
    }
    owner.call("PATCH", f"/students/{child['id']}", changed)
    guardian = moved["contacts"]["guardians"][0]["guardian"]
    phone = {"version": guardian["version"], "phone": "9111111111"}
    owner.call("PATCH", f"/guardians/{guardian['id']}", phone)

    old = admin.student(child)
    assert old["earlier_only"] and old["full_name"] == "Kavya Kumar" and old["contacts"] is None
    assert old["status"] == "former" and len(old["admissions"]) == 1 and len(old["places"]) == 1
    seen = admin.browser.get(f"/students/{child['id']}").text
    seen += admin.browser.post("/students/search", json={}).text
    seen += admin.browser.get(f"/audit-events?target_id={child['id']}").text
    for private in ("Secret", "9111111111", str(other.id)):
        assert private not in seen
    assert admin.names(text="secret") == [] and admin.names(text="kavya") == ["Kavya Kumar"]
    admin.get(f"/students/{child['id']}/restricted", 404)
    admin.call("PATCH", f"/students/{child['id']}", {"version": 1, "address": "X"}, 409)
    assert admin.listed(a, -5) == ["Kavya Kumar"]
    back = {"campus_id": str(admin.campuses[0]), "joined_on": day()}
    admin.call("POST", f"/students/{child['id']}/admissions", back, 409)

    new = Records(org, org.person("school_administrator", 1), school=1)
    shown = new.student(child)
    assert shown["full_name"] == "Secret Name" and shown["places"] == []
    earlier = next(x for x in shown["admissions"] if x["other_school"])
    assert earlier["number"] is None and earlier["campus_id"] is None


def test_certificates(org, admin):
    first, second = admin.add("One Child"), admin.add("Two Child")
    row = first["admissions"][0]
    body = {"version": 1, "number": "TC 1", "issued_on": day()}
    admin.call("PUT", f"/admissions/{row['id']}/transfer-certificate", body, 409)
    rows = [leave(admin, first), leave(admin, second)]
    urls = [f"/admissions/{r['id']}/transfer-certificate" for r in rows]
    admin.call("PUT", urls[0], {**body, "version": 2})
    again = {**body, "version": 2, "number": "tc1"}
    admin.refused("PUT", urls[1], again, 409, "number_used")
    change = {**body, "version": 3, "number": "TC 2"}
    admin.refused("PUT", urls[0], change, 422, "reason_required")
    admin.call("PUT", urls[0], {**change, "reason": "Printed again"})
    event = org.events("admission.certificate")[-1]
    assert event.old_values["number"] == "TC 1" and event.new_values["reason"] == "Printed again"
    admin.call("PUT", urls[0], {**change, "version": 4, "issued_on": day(2), "reason": "xxx"}, 422)
