"""Story 8: enquiries and the short public form."""

from tests.integration.test_admission_applying import form, opened
from tests.integration.test_admission_deciding import school_day


def enquiry(**values):
    return {"contact_name": "Lata Das", "phone": "9876500011", "source": "phone", **values}


def test_an_enquiry_is_called_back_and_becomes_an_application(world):
    _, _, staff, base, class_id = opened(world, documents=[])
    today = str(school_day())
    one = staff.post(f"{base}/enquiries", json=enquiry(next_on=today, child_name="Mina Das"))
    assert one.status_code == 201, one.text
    staff.post(f"{base}/enquiries", json=enquiry(contact_name="Om Pal", source="visit"))
    [due] = staff.get(f"{base}/enquiries?due=true").json()["items"]
    assert due["contact_name"] == "Lata Das"
    body = {**form(class_id, name="Mina Das"), "source": "office", "enquiry_id": due["id"]}
    body.pop("is_parent", None)
    made = staff.post(f"{base}/applications", json=body)
    assert made.status_code == 201, made.text
    [applied] = staff.get(f"{base}/enquiries?status=applied").json()["items"]
    assert applied["application_id"] == made.json()["id"]
    assert staff.get(f"{base}/enquiries?due=true").json()["items"] == []


def test_closing_needs_a_reason(world):
    _, _, staff, base, _ = opened(world, documents=[])
    made = staff.post(f"{base}/enquiries", json=enquiry()).json()
    address = f"/enquiries/{made['id']}"
    assert staff.patch(address, json={"version": 1, "status": "closed"}).status_code == 422
    closed = staff.patch(address, json={"version": 1, "status": "closed", "reason": "Moved away"})
    assert closed.json()["status"] == "closed", closed.text
    assert staff.get(f"{base}/enquiries?status=open").json()["items"] == []


def test_the_public_form_only_when_the_school_offers_it(world):
    org, setup, staff, base, _ = opened(world, documents=[])
    address = f"/apply/schools/{setup.school_id}/enquiries"
    body = {"contact_name": "Lata Das", "phone": "9876500011", "notice_number": 1}
    family = org.browser()
    assert family.post(address, json=body).status_code == 404
    settings = staff.get(f"{base}/settings").json()
    on = {"version": settings["version"], "enquiry_form": True}
    assert staff.patch(f"{base}/settings", json=on).status_code == 200
    sent = family.post(address, json=body)
    assert sent.status_code == 204, sent.text
    [row] = staff.get(f"{base}/enquiries").json()["items"]
    assert (row["source"], row["next_on"]) == ("website", str(school_day()))
    for _ in range(9):
        family.post(address, json=body)
    assert family.post(address, json=body).status_code == 429
