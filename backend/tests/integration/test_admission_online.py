"""Story 6: a family of an applicant pays online (FR-026, FR-028, research R5)."""

import secrets

from sqlalchemy import select

from erp.adapters.payments import invented
from erp.core.tenancy import tenant_transaction
from erp.modules.payments.models import OnlinePayment, OnlineRefund
from tests.integration.test_admission_admitting import admit
from tests.integration.test_admission_deciding import decide
from tests.integration.test_admission_fees import applied


def online(world):
    """An applicant at a school that takes payments with the invented provider."""
    org, setup, staff, base, family, id_ = applied(world)
    school = f"/schools/{setup.school_id}"
    key = f"inv_test_{secrets.token_hex(6)}"
    owner = staff

    def version():
        return owner.get(f"{school}/payment-setup").json()["version"]

    account = {
        "version": version(), "provider": "invented", "key_id": key,
        "key_secret": "secret of the key", "message_secret": "message secret",
    }  # fmt: skip
    assert owner.put(f"{school}/payment-account", json=account).status_code == 200
    on = {"version": version(), "online": True}
    assert owner.patch(f"{school}/payment-settings", json=on).status_code == 200
    return org, setup, staff, base, family, id_, key


def start(family, kind, expected, key=None):
    headers = {"Idempotency-Key": key or secrets.token_hex(12)}
    body = {"kind": kind, "expected": expected}
    return family.post("/apply/application/payments", json=body, headers=headers)


def pay(family, key, attempt):
    """The family pays at the provider, comes back and asks."""
    number = invented.pay(key, attempt["checkout"]["fields"]["order_id"], "paid")
    found = family.get(f"/apply/application/payments/{attempt['id']}")
    assert found.status_code == 200, found.text
    return number, found.json()


def test_a_family_pays_once_and_gets_a_receipt(world):
    org, setup, staff, _base, family, _id, key = online(world)
    assert family.get("/apply/application").json()["online"] is True
    assert start(family, "application", 100).json()["code"] == "changed"
    assert start(family, "admission", 150000).json()["code"] == "status_conflict"
    started = start(family, "application", 50000, "k" * 12)
    assert started.status_code == 201, started.text
    attempt = started.json()
    assert attempt["checkout"] and attempt["receipt_number"] is None
    number, found = pay(family, key, attempt)
    assert found["status"] == "confirmed" and found["receipt_number"]
    family.get(f"/apply/application/payments/{attempt['id']}")  # asking again enters nothing
    with tenant_transaction(org.id) as db:
        [row] = db.scalars(select(OnlinePayment))
        assert row.provider_payment_id == number and row.student_id is None
    mine = family.get("/apply/application").json()
    assert mine["fees"][0]["paid"] == 50000
    assert start(family, "application", 50000).json()["code"] == "already_paid"
    [line] = staff.get(f"/schools/{setup.school_id}/online-payments").json()["items"]
    assert (line["student_id"], line["status"]) == (None, "confirmed")
    assert line["full_name"] and line["receipt_number"] == found["receipt_number"]


def test_an_online_admission_fee_moves_to_the_student(world):
    org, _setup, staff, base, family, id_, key = online(world)
    assert decide(staff, base, [id_]).status_code == 200
    family.post("/apply/application/offer", json={"accept": True})
    attempt = start(family, "admission", 150000).json()
    pay(family, key, attempt)
    made = admit(staff, f"/admission-applications/{id_}")
    assert made.status_code == 201, made.text
    student = made.json()["student_id"]
    assert staff.get(f"/students/{student}/fees").json()["advance"] == 150000
    with tenant_transaction(org.id) as db:
        [row] = db.scalars(select(OnlinePayment))
        assert str(row.student_id) == student and row.entry_id


def test_a_late_payment_of_an_admitted_child_goes_to_the_account(world):
    _org, _setup, staff, base, family, id_, key = online(world)
    assert decide(staff, base, [id_]).status_code == 200
    family.post("/apply/application/offer", json={"accept": True})
    attempt = start(family, "admission", 150000).json()
    made = admit(staff, f"/admission-applications/{id_}")
    assert made.status_code == 201, made.text
    _, found = pay(family, key, attempt)
    assert found["status"] == "confirmed"
    student = made.json()["student_id"]
    assert staff.get(f"/students/{student}/fees").json()["advance"] == 150000


def test_a_family_sees_only_its_own_payment(world):
    org, _setup, _staff, _base, family, _id, _key = online(world)
    attempt = start(family, "application", 50000).json()
    stranger = org.browser()
    assert stranger.get(f"/apply/application/payments/{attempt['id']}").status_code == 401


def test_online_money_goes_back_the_way_it_came(world):
    org, _setup, staff, _base, family, id_, key = online(world)
    attempt = start(family, "application", 50000).json()
    pay(family, key, attempt)
    [money] = staff.get(f"/admission-applications/{id_}").json()["money"]
    body = {"amount": 50000, "method": "cash", "reason": "Moving away"}
    asked = staff.post(f"/applicant-money/{money['id']}/refunds", json=body)
    assert asked.status_code == 201, asked.text
    other = org.person("organization_administrator").browser
    decision = f"/applicant-refunds/{asked.json()['id']}/decision"
    assert other.post(decision, json={"version": 1, "approve": True}).status_code == 200
    org.world.work()  # the refund is sent to the provider
    with tenant_transaction(org.id) as db:
        [row] = db.scalars(select(OnlineRefund))
        assert row.amount == 50000 and row.status in ("sent", "done")
    assert family.get("/apply/application").json()["fees"][0]["paid"] == 0
