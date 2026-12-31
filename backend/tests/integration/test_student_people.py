"""Story 1: students, guardians and admission numbers."""

import io
from concurrent.futures import ThreadPoolExecutor

import pytest
from PIL import Image
from sqlalchemy import text

from erp.core.tenancy import tenant_transaction
from tests.student_api import Records, day, guardian


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def admin(org):
    return Records(org, org.person("school_administrator", 0))


def test_a_student_gets_the_next_number_and_shares_guardians(org, admin):
    url = f"/schools/{admin.school_id}/next-admission-number"
    assert admin.get(url) == {"number": "0001"}
    father = {**guardian("Ravi Kumar", "9876500000"), "relationship": "father"}
    first = admin.add(guardians=[guardian(), father])
    assert first["admission_number"] == "0001" and first["status"] == "present"
    links = first["contacts"]["guardians"]
    assert [(x["guardian"]["phone"], x["is_main"]) for x in links] == [
        ("+919876543210", True),
        ("+919876500000", False),
    ]
    found = admin.call("POST", "/guardians/search", {"text": "meena"})
    assert [p["full_name"] for p in found[0]["students"]] == ["Kavya Kumar"]
    same = [{"relationship": "mother", "guardian_id": found[0]["guardian"]["id"]}]
    second = admin.add("Arjun Kumar", guardians=same)
    assert second["admission_number"] == "0002"
    link = second["contacts"]["guardians"][0]
    assert link["shared_with"] == 1
    change = {"version": 1, "phone": "9000000001"}
    admin.call("PATCH", f"/guardians/{link['guardian']['id']}", change)
    for student in (first, second):
        shown = admin.student(student)["contacts"]["guardians"][0]["guardian"]
        assert shown["phone"] == "+919000000001"
    with tenant_transaction(org.id) as db:  # no account and no message (FR-010)
        assert db.scalar(text("SELECT count(*) FROM jobs WHERE kind LIKE 'send%'")) == 0


def test_numbers_are_never_used_twice(admin):
    first = admin.add(admission_number="A 7")
    fields = admin.refused(
        "POST",
        f"/schools/{admin.school_id}/students",
        admin.body("Other Child", admission_number="a7"),
        409,
        "number_used",
    )
    assert fields == {"admission_number": "used"}
    admin.call("DELETE", f"/students/{first['id']}", status=204)
    again = admin.body("Other Child", admission_number="A7")
    admin.refused("POST", f"/schools/{admin.school_id}/students", again, 409, "number_used")
    settings = {"version": 0, "number_prefix": "HS/{year}/", "number_digits": 3}
    admin.call("PATCH", f"/schools/{admin.school_id}/student-settings", settings)
    year = day(-50)[:4]
    assert admin.add("Third Child")["admission_number"] == f"HS/{year}/001"


def test_two_students_added_at_once_get_different_numbers(admin):
    with ThreadPoolExecutor(4) as pool:
        found = list(pool.map(lambda i: admin.add(f"Child {i}")["admission_number"], range(4)))
    assert sorted(found) == ["0001", "0002", "0003", "0004"]


def test_changing_identity_needs_a_reason_and_keeps_the_earlier_values(org, admin):
    student = admin.add()
    url = f"/students/{student['id']}"
    body = {"version": student["version"], "full_name": "Kavitha Kumar"}
    admin.refused("PATCH", url, body, 422, "reason_required")
    admin.call("PATCH", url, {**body, "reason": "Spelling on the certificate"})
    admin.refused("PATCH", url, {**body, "address": "X"}, 409, "changed")
    event = org.events("student.updated")[-1]
    assert event.old_values["name"] == "Kavya Kumar"
    assert event.new_values["name"] == "Kavitha Kumar" and event.new_values["reason"]
    number = {"version": 1, "number": "99"}
    admission = f"/admissions/{student['admissions'][0]['id']}"
    admin.refused("PATCH", admission, number, 422, "reason_required")
    assert admin.call("PATCH", admission, {**number, "reason": "Old book"})["number"] == "99"


def test_what_is_refused(admin):
    url = f"/schools/{admin.school_id}/students"
    wrong = [
        {"guardians": []},
        {"guardians": [guardian(phone="1234567")]},
        {"born_on": day(1)},
        {"aadhaar": "1234"},
        {"campus_id": str(admin.org.schools[1].campuses[0])},
        {"guardians": [{"relationship": "mother"}]},
    ]
    for change in wrong:
        admin.call("POST", url, admin.body(**change) if "aadhaar" not in change
                   else {**admin.body(), **change}, 422)  # fmt: skip


def test_the_duplicate_warning_reveals_only_what_may_be_seen(org, admin):
    owner = Records(org, org.person("organization_administrator"))
    elsewhere = Records(org, owner.person, school=1)
    elsewhere.add("Same Name")
    url = f"/schools/{admin.school_id}/students"
    asked = {"full_name": "same  NAME", "born_on": "2015-06-21"}
    hidden = admin.call("POST", f"{url}/check-duplicates", asked)
    assert hidden == {"students": [], "others": True}
    admin.refused("POST", url, admin.body("Same Name"), 409, "possible_duplicate")
    admin.add("Same Name", confirm_duplicate=True)
    seen = admin.call("POST", f"{url}/check-duplicates", asked)
    assert len(seen["students"]) == 1 and seen["others"]


def test_one_main_contact_and_unused_guardians_are_deleted(org, admin):
    student = admin.add()
    main = student["contacts"]["guardians"][0]
    admin.call("DELETE", f"/guardian-links/{main['id']}", status=409)
    url = f"/students/{student['id']}/guardians"
    new = admin.call("POST", url, {**guardian("New Main", "9000000002"), "is_main": True}, 201)
    links = admin.student(student)["contacts"]["guardians"]
    assert [x["is_main"] for x in links] == [True, False] and links[0]["id"] == new["id"]
    admin.call("DELETE", f"/guardian-links/{main['id']}", status=204)
    with tenant_transaction(org.id) as db:
        assert db.scalar(text("SELECT count(*) FROM guardians")) == 1


def test_photographs_are_redrawn_and_replaced(org, admin, world):
    student = admin.add()
    picture = io.BytesIO()
    exif = Image.Exif()
    exif[0x010E] = "SECRET PLACE"
    Image.new("RGB", (900, 600), "red").save(picture, "JPEG", exif=exif)
    url = f"/students/{student['id']}/photo"
    first = admin.upload(url, picture.getvalue(), "a.jpg", 200)["photo"]
    shown = admin.browser.get(url)
    assert shown.headers["content-type"] == "image/webp" and b"SECRET" not in shown.content
    assert admin.upload(url, picture.getvalue(), "a.jpg", 200)["photo"] != first
    admin.upload(url, b"%PDF-1.4 not a picture", "a.jpg", 422)
    admin.call("DELETE", url, status=204)
    admin.get(url, 404)
    world.work()


def test_a_placed_student_cannot_be_deleted(admin):
    _, _, section = admin.ready("A")
    student = admin.add(section_id=section["id"])
    assert student["place"]["section_name"] == "A"
    admin.refused("DELETE", f"/students/{student['id']}", None, 409, "in_use")
