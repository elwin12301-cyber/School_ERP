"""Story 6: application and admission fees at the office, refunds and carrying over."""

from tests.integration.test_admission_admitting import admit
from tests.integration.test_admission_applying import form, opened, send
from tests.integration.test_admission_deciding import decide, school_day

FEES = {
    "application_fee": 50000,
    "application_fee_name": "Form fee",
    "application_fee_required": True,
    "admission_fee": 150000,
    "admission_fee_name": "Admission fee",
}


def applied(world):
    school = opened(world, documents=[], **FEES)
    org, setup, staff, base, class_id = school
    family = org.browser()
    sent = send(family, setup, form(class_id)).json()
    family.post("/apply/open", json=sent)
    [line] = staff.get(f"{base}/applications").json()["items"]
    return org, setup, staff, base, family, line["id"]


def take(staff, application_id, kind, amount, key):
    body = {"kind": kind, "expected": amount, "method": "cash"}
    address = f"/admission-applications/{application_id}/payments"
    return staff.post(address, json=body, headers={"Idempotency-Key": key})


def offered_and_paid(world):
    org, setup, staff, base, family, id_ = applied(world)
    assert decide(staff, base, [id_]).status_code == 200
    family.post("/apply/application/offer", json={"accept": True})
    assert take(staff, id_, "application", 50000, "a").status_code == 201
    assert take(staff, id_, "admission", 150000, "b").status_code == 201
    return org, setup, staff, base, family, id_


def day_of(staff, setup):
    return staff.get(f"/schools/{setup.school_id}/my-fee-day").json()


def test_a_fee_is_entered_once_with_a_receipt(world):
    org, setup, staff, base, family, id_ = applied(world)
    class_id = staff.get(f"/admission-applications/{id_}").json()["round_class_id"]
    assert family.get("/apply/application").json()["state"] == "missing"
    assert staff.get(f"{base}/applications").json()["items"][0]["fee_due"] is True
    wrong = take(staff, id_, "application", 100, "x")
    assert wrong.json()["code"] == "changed"
    early = take(staff, id_, "admission", 150000, "y")
    assert early.json()["code"] == "status_conflict"
    first = take(staff, id_, "application", 50000, "k")
    assert first.status_code == 201, first.text
    again = take(staff, id_, "application", 50000, "k")
    assert again.json()["number"] == first.json()["number"]
    assert take(staff, id_, "application", 50000, "other").json()["code"] == "already_paid"
    mine = family.get("/apply/application").json()
    assert mine["state"] == "received" and mine["fees"][0]["paid"] == 50000
    money = staff.get(f"/admission-applications/{id_}").json()["money"]
    address = f"/apply/application/receipts/{money[0]['id']}"
    assert family.get(address).status_code == 200
    # Another family, signed in to its own application, does not get it.
    stranger = org.browser()
    other = send(stranger, setup, form(class_id, name="Bina Rao"), "second").json()
    stranger.post("/apply/open", json=other)
    assert stranger.get(address).status_code == 404


def test_the_admission_fee_moves_to_the_student_and_counts_once(world):
    _, setup, staff, _, _, id_ = offered_and_paid(world)
    before = day_of(staff, setup)
    assert before["expected_cash"] == 200000
    receipts = {
        m["kind"]: m["receipt_number"]
        for m in staff.get(f"/admission-applications/{id_}").json()["money"]
    }
    made = admit(staff, f"/admission-applications/{id_}")
    assert made.status_code == 201, made.text
    account = staff.get(f"/students/{made.json()['student_id']}/fees").json()
    # Only the admission fee, as an advance, with the number that was given at the office.
    assert account["advance"] == 150000, account
    assert receipts["admission"] in str(account) and receipts["application"] not in str(account)
    assert day_of(staff, setup) == before
    today = str(school_day())
    report = staff.get(
        f"/schools/{setup.school_id}/fee-report?from={today}&to={today}&group=method"
    ).json()
    assert report["collected"] == 200000, report


def test_money_is_returned_only_by_two_people(world):
    org, setup, staff, _, _, id_ = offered_and_paid(world)
    money = staff.get(f"/admission-applications/{id_}").json()["money"]
    [admission] = [m for m in money if m["kind"] == "admission"]
    address = f"/applicant-money/{admission['id']}/refunds"
    more = {"amount": 200000, "method": "cash", "reason": "Moving away"}
    assert staff.post(address, json=more).json()["code"] == "more_than_paid"
    asked = staff.post(address, json={**more, "amount": 150000})
    assert asked.status_code == 201, asked.text
    refund = asked.json()
    decision = f"/applicant-refunds/{refund['id']}/decision"
    own = staff.post(decision, json={"version": 1, "approve": True})
    assert own.json()["code"] == "own_request"
    waiting = admit(staff, f"/admission-applications/{id_}")
    assert waiting.json()["code"] == "refund_waiting"
    other = org.person("organization_administrator").browser
    approved = other.post(decision, json={"version": 1, "approve": True})
    assert approved.status_code == 200, approved.text
    assert day_of(staff, setup)["expected_cash"] == 50000
