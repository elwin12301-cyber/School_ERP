"""Story 5: an accepted applicant becomes a student."""

from tests.integration.test_admission_applying import PDF, form, opened, send
from tests.integration.test_admission_deciding import day, decide


def accepted(world, name="Anu Rao", key="first", school=None, **sent):
    """An application with a file, offered and accepted."""
    org, setup, staff, base, class_id = school or opened(world)
    family = org.browser()
    one = send(family, setup, form(class_id, name=name, **sent), key).json()
    family.post("/apply/open", json=one)
    family.post(
        "/apply/application/documents",
        data={"kind": "birth_certificate"},
        files={"file": ("birth.pdf", PDF, "application/pdf")},
    )
    [line] = [
        x for x in staff.get(f"{base}/applications").json()["items"] if x["number"] == one["number"]
    ]
    assert decide(staff, base, [line["id"]]).status_code == 200
    answered = family.post("/apply/application/offer", json={"accept": True})
    assert answered.status_code == 200, answered.text
    return (org, setup, staff, base, class_id), family, f"/admission-applications/{line['id']}"


def admit(staff, address, **values):
    body = {"version": staff.get(address).json()["version"], "joined_on": day(0), **values}
    return staff.post(f"{address}/admit", json=body)


def test_the_student_is_made_from_the_application(world):
    (org, _, staff, _, _), family, address = accepted(world, previous_school="Little Flower")
    proposed = staff.get(f"{address}/admission-proposal").json()
    assert proposed["students"] == [] and proposed["guardians"] == []
    made = admit(staff, address)
    assert made.status_code == 201, made.text
    student = staff.get(f"/students/{made.json()['student_id']}").json()
    assert student["full_name"] == "Anu Rao"
    assert student["personal"]["previous_school"] == "Little Flower"
    assert [g["guardian"]["full_name"] for g in student["contacts"]["guardians"]] == ["Meena Rao"]
    [document] = staff.get(f"/students/{student['id']}/documents").json()
    assert document["name"] == "Birth certificate"
    assert staff.get(address).json()["state"] == "admitted"
    assert family.get("/apply/application").json()["state"] == "admitted"
    again = admit(staff, address)
    assert again.json()["code"] == "already_admitted"
    assert all("Anu" not in str(e) for e in org.events() if e.action == "application.admitted")


def test_a_sisters_guardian_is_offered_and_used(world):
    school, _, first = accepted(world)
    staff = school[2]
    assert admit(staff, first).status_code == 201
    _, _, second = accepted(world, name="Bina Rao", key="second", school=school)
    [known] = staff.get(f"{second}/admission-proposal").json()["guardians"]
    assert known["position"] == 0 and known["name"] == "Meena Rao"
    made = admit(staff, second, guardian_matches={"0": known["guardian_id"]})
    assert made.status_code == 201, made.text
    contacts = staff.get(f"/students/{made.json()['student_id']}").json()["contacts"]
    assert contacts["guardians"][0]["guardian"]["id"] == known["guardian_id"]
    assert contacts["guardians"][0]["shared_with"] == 1


def test_a_failed_admission_leaves_nothing_behind(world):
    school, _, first = accepted(world)
    staff = school[2]
    number = admit(staff, first)
    taken = staff.get(f"/students/{number.json()['student_id']}").json()
    _, _, second = accepted(world, name="Bina Rao", key="second", school=school)
    used = taken["admission_number"]
    failed = admit(staff, second, admission_number=used)
    assert failed.json()["code"] == "number_used", failed.text
    assert staff.get(second).json()["state"] == "accepted"
    assert staff.get(second).json()["student_id"] is None
    assert staff.get(f"{second}/admission-proposal").json()["students"] == []


def test_only_an_accepted_offer_is_admitted(world):
    org, setup, staff, base, class_id = opened(world)
    send(org.browser(), setup, form(class_id))
    [line] = staff.get(f"{base}/applications").json()["items"]
    refused = admit(staff, f"/admission-applications/{line['id']}")
    assert refused.json()["code"] == "status_conflict"


def test_a_child_with_the_same_name_needs_a_choice(world):
    school, _, first = accepted(world)
    staff = school[2]
    admit(staff, first)
    _, _, second = accepted(world, key="second", school=school)
    [same] = staff.get(f"{second}/admission-proposal").json()["students"]
    assert admit(staff, second).json()["code"] == "possible_duplicate"
    # At school today, so not a child who returns.
    still = admit(staff, second, student_id=same["id"])
    assert still.json()["code"] == "status_conflict", still.text
    assert admit(staff, second, confirm_duplicate=True).status_code == 201


def test_a_former_student_returns_to_the_same_record(world):
    school, _, first = accepted(world)
    staff = school[2]
    student_id = admit(staff, first).json()["student_id"]
    [stay] = staff.get(f"/students/{student_id}").json()["admissions"]
    left = {"version": 1, "last_day": day(0), "reason": "moved_away"}
    assert staff.post(f"/admissions/{stay['id']}/leaving", json=left).status_code == 200
    _, _, second = accepted(world, key="second", school=school)
    returned = admit(staff, second, student_id=student_id, joined_on=day(1))
    assert returned.status_code == 201, returned.text
    assert returned.json()["student_id"] == student_id
    assert len(staff.get(f"/students/{student_id}").json()["admissions"]) == 2
