"""Story 5, second part: does the money in the bank fit the accounts (FR-024, research R10)."""

from datetime import timedelta
from uuid import UUID

import pytest
from sqlalchemy import select, update

from erp.core import clock
from erp.core.jobs import Job
from erp.core.tenancy import tenant_transaction
from erp.modules.payments.models import PaymentAttempt
from tests.payment_api import Paying


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def school(org):
    return Paying(org, "Anu A", "Bala B").open()


def test_a_transfer_that_fits(school):
    _, one = school.paid("Anu A")
    _, two = school.paid("Bala B", 2)
    school.line("setl_1", "payment", one, 100_000, charge=2_000, tax=360)
    school.line("setl_1", "payment", two, 200_000, charge=4_000, tax=720)
    for _ in range(2):
        school.read_settlements()
    (found,) = school.cashier.get(school.url("settlements"))["items"]
    assert (found["payments"], found["refunds"]) == (300_000, 0)
    assert (found["charges"], found["tax"], found["amount"]) == (6_000, 1_080, 292_920)
    assert found["bank_reference"] == "UTR1" and found["problems"] == 0
    detail = school.cashier.get(f"/settlements/{found['id']}")
    assert {x["full_name"] for x in detail["lines"]} == {"Anu A", "Bala B"}
    assert all(x["matched"] and x["receipt_number"] for x in detail["lines"])
    assert all(p["settled_on"] for p in school.payments())
    assert school.problems() == []


def test_a_line_that_comes_later(school):
    _, one = school.paid("Anu A")
    school.line("setl_1", "payment", one, 100_000)
    school.read_settlements()
    school.line("setl_1", "other", "adj_1", -500)
    school.read_settlements()
    (found,) = school.cashier.get(school.url("settlements"))["items"]
    assert found["amount"] == 99_500 and found["problems"] == 1
    (problem,) = school.problems()
    assert (problem["kind"], problem["amount"]) == ("unknown_line", 500)


def test_a_payment_that_only_the_provider_has(org, school):
    """Scenario 5.4: confirmed with the provider and entered."""
    family = school.parent()
    attempt = school.start(family)
    number = school.pay(attempt)
    school.line("setl_1", "payment", number, 100_000, reference=UUID(attempt["id"]).hex)
    school.read_settlements()
    assert school.state(family, attempt)["status"] == "confirmed"
    assert school.owner.account("Anu A")["balance"] == 100_000
    assert school.problems() == []


def test_what_the_provider_says_differently(school):
    family = school.parent()
    attempt = school.start(family)
    reference = UUID(attempt["id"]).hex
    _, paid = school.paid("Bala B")
    school.line("setl_1", "payment", "pay_missing", 100_000, reference=reference)
    school.line("setl_1", "payment", "pay_shop", 7_000, reference="order of a shop")
    school.line("setl_1", "payment", paid, 90_000)
    school.line("setl_1", "refund", "rfnd_unknown", -3_000)
    for _ in range(2):
        school.read_settlements()
    found = {p["kind"]: p for p in school.problems(status="open")}
    assert set(found) == {"not_in_accounts", "unknown_line", "other_amount"}
    assert len(school.problems()) == 4
    assert found["not_in_accounts"]["full_name"] == "Anu A"
    (transfer,) = school.cashier.get(school.url("settlements"))["items"]
    assert transfer["problems"] == 4


def test_money_that_did_not_arrive_in_a_week(org, school):
    school.paid("Anu A")
    _, old = school.paid("Bala B")
    school.read_settlements()
    assert school.problems() == []
    from erp.modules.payments import settlements

    days, settlements.DAYS = settlements.DAYS, 0
    try:
        school.read_settlements()
    finally:
        settlements.DAYS = days
    problems = school.problems()
    assert [p["kind"] for p in problems] == ["not_settled"] * 2
    assert old in {p["provider_number"] for p in problems}


def test_every_night(org, school):
    with tenant_transaction(org.id) as db:
        jobs = db.scalars(select(Job).where(Job.kind == "read_settlements")).all()
        assert len(jobs) == 1 and jobs[0].run_after > clock.now()
        db.execute(update(Job).where(Job.id == jobs[0].id).values(run_after=clock.now()))
    org.world.work()
    with tenant_transaction(org.id) as db:
        states = db.scalars(select(Job.status).where(Job.kind == "read_settlements")).all()
    assert sorted(states) in (["done", "queued"], ["done"])


def test_lists_are_for_one_school(org, school, world):
    school.paid("Anu A")
    stranger = org.person("accountant", 1)
    for rest in ("online-payments", "settlements", "payment-problems"):
        assert stranger.browser.get(school.url(rest)).status_code == 404
    with tenant_transaction(org.id) as db:
        attempt = db.scalar(select(PaymentAttempt.id))
    assert stranger.browser.post(f"/payment-attempts/{attempt}/check").status_code == 404
    other = world.org().person("organization_administrator")
    assert other.browser.post(f"/payment-attempts/{attempt}/check").status_code == 404


def test_finding_payments(school):
    school.paid("Anu A")
    school.start(school.parent("Bala B"), "Bala B")
    assert len(school.payments()) == 2
    (one,) = school.payments("status=started")
    assert one["full_name"] == "Bala B" and one["receipt_id"] is None
    (one,) = school.payments(f"student_id={school.owner.id('Anu A')}")
    assert one["status"] == "confirmed"
    later = (clock.now() + timedelta(days=2)).date()
    assert school.payments(f"first_day={later}") == []
    number = school.payments("status=started")[0]["attempt_id"]
    found = school.cashier.call("POST", f"/payment-attempts/{number}/check")
    assert found["status"] == "started"
