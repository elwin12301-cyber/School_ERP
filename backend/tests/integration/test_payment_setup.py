"""Story 5, first part: connecting the school's account (FR-015, FR-027, FR-029)."""

import pytest
from sqlalchemy import select, text

from erp.adapters.payments import invented
from erp.core.jobs import Job
from erp.core.tenancy import tenant_transaction
from erp.modules.payments.models import PaymentAccount
from tests.payment_api import Paying


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def school(org):
    return Paying(org)


def test_connecting(org, school):
    found = school.setup()
    assert (found["status"], found["online"], found["version"]) == ("none", False, 0)
    assert found["providers"] == ["razorpay", "invented"] and found["message_address"] is None
    found = school.connect()
    assert (found["status"], found["test"]) == ("working", True)
    assert found["key_ending"] == school.key[-4:] and not found["online"]
    assert found["message_address"].startswith(f"http://{org.slug}.erp.test/api/v1/")
    found = school.settings(online=True)
    assert found["online"] and found["version"] == 2
    (event,) = org.events("payment_account.connected")
    assert event.new_values == {"provider": "invented", "key_ending": school.key[-4:], "test": True}


def test_secrets_are_never_shown_or_kept_readable(org, school):
    shown = str(school.connect()) + str(school.setup())
    with tenant_transaction(org.id) as db:
        stored = str(db.execute(text("SELECT * FROM payment_accounts")).all())
        stored += str(db.execute(text("SELECT new_values, old_values FROM audit_events")).all())
        stored += str(db.scalars(select(Job.payload)).all())
    for secret in ("secret of the key", school.message_secret):
        assert secret not in shown and secret not in stored
    assert school.key not in shown


def test_wrong_keys(org, school):
    school.connect(409, key_secret="wrong")
    school.connect(409, key_id="inv_live_1")
    school.connect(409, provider="razorpay", key_id="rzp_live_1")
    assert school.setup()["status"] == "none"
    reasons = [e.new_values["reason"] for e in org.events("payment_account.refused")]
    assert sorted(reasons) == ["not accepted by the provider", *["wrong kind of keys"] * 2]


def test_not_without_a_working_account(org, school):
    school.settings(409, online=True)
    school.settings(part_payments=True, lowest_amount=50_000)
    found = school.setup()
    assert found["part_payments"] and found["lowest_amount"] == 50_000 and not found["online"]
    school.open()
    with tenant_transaction(org.id) as db:
        db.scalars(select(PaymentAccount)).one().status = "unchecked"
    family = school.parent()
    school.start(family, status=409)
    assert not family.child(school.owner.kids["Anu A"], "/fees")["online"]


def test_changing_keys(org, school):
    school.open()
    first = school.account_id
    old = school.message_secret
    school.message_secret = "a new secret of messages"
    school.connect()
    assert school.account_id == first
    school.send("payment.captured", "pay_1", secret=old)  # still on its way
    school.send("payment.captured", "pay_2")
    school.key = "inv_test_another"
    school.connect()
    assert school.account_id != first and school.setup()["online"]
    with tenant_transaction(org.id) as db:
        states = [a.status for a in db.scalars(select(PaymentAccount).order_by(PaymentAccount.id))]
    assert states == ["replaced", "working"]


def test_the_old_message_secret_ends(time, school):
    school.open()
    old, school.message_secret = school.message_secret, "a new secret of messages"
    school.connect()
    address = school.setup()["message_address"]
    time.forward(hours=25)
    body, signature = invented.sign(old, "payment.captured", "pay_1")
    path = address.split("/api/v1")[1]
    answer = school.org.browser().post(path, content=body, headers={"X-Signature": signature})
    assert answer.status_code == 400


def test_two_people_change_at_once(school):
    body = {"version": 0, "part_payments": True}
    school.owner.call("PATCH", school.url("payment-settings"), body)
    school.owner.call("PATCH", school.url("payment-settings"), body, 409)


def test_who_may(org, school):
    school.connect(403, who=school.cashier)
    school.settings(403, who=school.cashier, online=False)
    school.cashier.get(school.url("payment-setup"))
    other = school.owner.as_person(org.person("teacher", 0))
    other.get(school.url("payment-setup"), 403)
    elsewhere = org.person("accountant", 1)
    answer = elsewhere.browser.get(school.url("payment-setup"))
    assert answer.status_code == 404


def test_keys_need_a_fresh_proof_of_identity(time, school):
    school.connect()
    time.forward(minutes=11)
    school.connect(403)
    school.settings(403, online=True)
    school.settings(part_payments=True)
