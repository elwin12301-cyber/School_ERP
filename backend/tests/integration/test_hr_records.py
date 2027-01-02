"""Story 1: one record for each staff member, corrections and documents."""

from sqlalchemy import select

from erp.core.tenancy import tenant_transaction
from erp.modules.audit.models import AuditEvent

PDF = b"%PDF-1.4 invented"


def turn_on(org, school: int = 0):
    admin = org.person("school_administrator", school).browser
    base = f"/hr/schools/{org.schools[school].id}"
    made = admin.patch(f"{base}/settings", json={"version": 0, "enabled": True})
    assert made.status_code == 200, made.text
    return admin, base


def details(org, campus: int = 0, school: int = 0, **more):
    return {
        "campus_id": str(org.schools[school].campuses[campus]),
        "full_name": "Ramu Driver",
        "born_on": "1980-05-04",
        "gender": "male",
        "phone": "98400 00000",
        "teaching": False,
        "designation": "Driver",
        "employment_type": "permanent",
        "joined_on": "2020-06-01",
        **more,
    }


def add(admin, base, body, status: int = 200):
    made = admin.post(f"{base}/staff", json=body)
    assert made.status_code == status, made.text
    return made.json()


def actions(org) -> list[str]:
    with tenant_transaction(org.id) as db:
        return [a for a in db.scalars(select(AuditEvent.action)) if a.startswith("hr_")]


def test_nothing_is_there_until_the_school_turns_it_on(world):
    org = world.org()
    admin = org.person("school_administrator", 0).browser
    base = f"/hr/schools/{org.schools[0].id}"
    assert admin.get(f"{base}/staff").status_code == 404
    assert add(admin, base, details(org), 404)["code"] == "not_found"
    assert admin.get(f"{base}/settings").json()["enabled"] is False


def test_a_teacher_with_an_account_and_a_driver_without_are_both_listed(world):
    org = world.org()
    teacher = org.person("teacher", 0, name="Anita Teacher")
    admin, base = turn_on(org)
    found = admin.get(f"{base}/accounts?q=anita").json()["items"]
    assert [a["user_id"] for a in found] == [str(teacher.id)]
    body = details(org, user_id=str(teacher.id), teaching=True, designation="Teacher")
    del body["full_name"]
    linked = add(admin, base, body)
    driver = add(admin, base, details(org))
    assert (linked["full_name"], linked["employee_number"]) == ("Anita Teacher", "EMP-0001")
    assert (driver["user_id"], driver["employee_number"]) == (None, "EMP-0002")
    listed = admin.get(f"{base}/staff").json()["items"]
    assert {r["full_name"] for r in listed} == {"Anita Teacher", "Ramu Driver"}
    assert [r["id"] for r in admin.get(f"{base}/staff?q=emp-0002").json()["items"]] == [
        driver["id"]
    ]
    assert admin.get(f"{base}/accounts?q=anita").json()["items"] == []
    again = details(org, user_id=str(teacher.id), born_on="1990-01-01")
    assert add(admin, base, again, 409)["code"] == "already_assigned"


def test_the_same_person_twice_is_asked_about(world):
    org = world.org()
    admin, base = turn_on(org)
    add(admin, base, details(org))
    assert add(admin, base, details(org), 409)["code"] == "possible_duplicate"
    second = add(admin, base, details(org, confirm_duplicate=True))
    assert second["employee_number"] == "EMP-0002"


def test_a_change_needs_the_latest_version(world):
    org = world.org()
    admin, base = turn_on(org)
    row = add(admin, base, details(org, email="ramu@example.com"))
    path = f"/hr/staff/{row['id']}"
    changed = admin.patch(path, json={"version": 1, "designation": "Head driver", "email": None})
    assert changed.status_code == 200, changed.text
    assert (changed.json()["designation"], changed.json()["email"]) == ("Head driver", None)
    assert admin.patch(path, json={"version": 1, "phone": "98400 11111"}).status_code == 409
    early = admin.patch(path, json={"version": 2, "joined_on": "1970-01-01"})
    assert early.status_code == 422


def test_documents_are_for_those_with_the_right_and_each_opening_is_recorded(world):
    org = world.org()
    admin, base = turn_on(org)
    row = add(admin, base, details(org))
    path = f"/hr/staff/{row['id']}/documents"
    sent = admin.post(
        path,
        data={"kind": "police_check", "expires_on": "2030-01-01"},
        files={"file": ("check.pdf", PDF, "application/pdf")},
    )
    assert sent.status_code == 200, sent.text
    got = admin.get(f"/hr/documents/{sent.json()['id']}")
    assert got.content == PDF and "attachment" in got.headers["content-disposition"]
    assert "hr_document.viewed" in actions(org)
    principal = org.person("principal", 0).browser
    assert principal.get(f"/hr/staff/{row['id']}").status_code == 200
    assert principal.get(path).status_code in (403, 404)
    assert principal.get(f"/hr/documents/{sent.json()['id']}").status_code in (403, 404)


def test_my_record_and_a_correction_that_another_person_answers(world):
    org = world.org()
    teacher = org.person("teacher", 0, name="Anita Teacher")
    nobody = org.person("teacher", 0).browser
    admin, base = turn_on(org)
    mine = add(admin, base, details(org, user_id=str(teacher.id), teaching=True))
    other = add(admin, base, details(org))
    own = teacher.browser.get("/me/staff")
    assert own.status_code == 200, own.text
    assert own.json()["staff"]["id"] == mine["id"]
    assert nobody.get("/me/staff").status_code == 404
    assert teacher.browser.get(f"/hr/staff/{other['id']}").status_code in (403, 404)
    asked = teacher.browser.post("/me/staff/corrections", json={"text": "My phone is wrong."})
    assert asked.status_code == 200, asked.text
    path = f"/hr/corrections/{asked.json()['id']}"
    [waiting] = admin.get(f"{base}/corrections").json()["items"]
    assert waiting["accepted"] is None
    assert admin.post(path, json={"accept": True}).json()["accepted"] is True
    assert admin.post(path, json={"accept": False}).status_code == 409
    assert teacher.browser.get("/me/staff").json()["corrections"][0]["accepted"] is True


def test_nobody_answers_their_own_correction(world):
    org = world.org()
    office = org.person("school_administrator", 0, name="Office Head")
    admin, base = turn_on(org)
    add(admin, base, details(org, user_id=str(office.id)))
    asked = office.browser.post("/me/staff/corrections", json={"text": "My name is wrong."})
    answer = office.browser.post(f"/hr/corrections/{asked.json()['id']}", json={"accept": True})
    assert (answer.status_code, answer.json()["code"]) == (409, "own_request")


def test_a_role_at_one_campus_covers_only_its_staff(world):
    org = world.org()
    admin, base = turn_on(org)
    here = add(admin, base, details(org))
    there = add(admin, base, details(org, campus=1, full_name="Sita Cook"))
    at_one = org.person("principal", 0, 0).browser
    assert [r["id"] for r in at_one.get(f"{base}/staff").json()["items"]] == [here["id"]]
    assert at_one.get(f"/hr/staff/{there['id']}").status_code == 404
    elsewhere = org.person("school_administrator", 1).browser
    assert elsewhere.get(f"{base}/staff").status_code == 404
    assert elsewhere.get(f"/hr/staff/{here['id']}").status_code == 404
