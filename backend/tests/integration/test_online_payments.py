"""Story 4: paying online. Every payment is entered exactly once (FR-016 to FR-023, SC-003)."""

import random
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

import pytest
from sqlalchemy import func, select, text, update

from erp.adapters.payments import invented
from erp.adapters.payments.base import KeysRefused, ProviderUnavailable
from erp.core.jobs import Job
from erp.core.tenancy import tenant_transaction
from erp.modules.fees.models import FeeEntry, Receipt
from erp.modules.payments import jobs
from erp.modules.payments.models import OnlinePayment, PaymentAttempt, ProviderMessage
from tests.payment_api import Paying


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def school(org):
    return Paying(org).open()


@pytest.fixture
def family(school):
    return school.parent()


def planned(org, attempt):
    """The timer, without waiting for it."""
    with tenant_transaction(org.id) as db:
        jobs.check_payment(db, {"attempt_id": attempt["id"], "planned": True})


def entered(org):
    with tenant_transaction(org.id) as db:
        online = FeeEntry.method == "online"
        return (
            db.scalar(select(func.count()).select_from(OnlinePayment)),
            db.scalar(select(func.count()).where(online, FeeEntry.kind == "payment")),
            db.scalar(select(func.count()).select_from(Receipt).where(Receipt.from_provider)),
        )


def test_an_instalment_is_paid(org, school, family):
    anu = school.owner.kids["Anu A"]
    attempt = school.start(family)
    assert attempt["amount"] == 100_000 and attempt["status"] == "started"
    fields = attempt["checkout"]["fields"]
    assert fields["amount"] == "100000" and fields["callback_url"].startswith(
        f"http://{org.slug}.erp.test/api/v1/payment-returns/"
    )
    assert "secret" not in str(attempt)
    school.cashier.pay("Anu A", 1_000)  # the series of receipts is the same
    number = school.pay(attempt)
    school.confirm(attempt, number)
    found = school.state(family, attempt)
    assert found["status"] == "confirmed" and found["checkout"] is None
    receipt = family.child(anu, f"/receipts/{found['receipt_id']}")
    assert receipt["number"].endswith("2")
    assert receipt["content"]["method"] == "online"
    assert receipt["content"]["collected_by"] == "Paid online"
    account = school.owner.account("Anu A")
    assert account["balance"] == 99_000 and account["advance"] == 1_000
    entry = school.owner.entry("Anu A", "payment")
    assert (entry["method"], entry["by"]) == ("online", "Payment provider")
    (row,) = school.payments()
    assert (row["status"], row["way"], row["receipt_number"]) == (
        "confirmed", "upi", receipt["number"],
    )  # fmt: skip
    (event,) = org.events("payment.confirmed")
    assert event.actor_user_id is None and event.actor_label == "Payment provider"
    assert org.events("payment.started")[0].actor_user_id is not None
    school.cashier.get(f"/fee-receipts/{found['receipt_id']}")


def test_the_same_news_many_times(org, school, family):
    attempt = school.start(family)
    number = school.pay(attempt)
    message = school.confirm(attempt, number)
    for _ in range(3):
        school.confirm(attempt, number, message=message)  # the same message
        school.confirm(attempt, number)  # another message about the same payment
        planned(org, attempt)
        school.state(family, attempt)
    assert entered(org) == (1, 1, 1)
    with tenant_transaction(org.id) as db:
        assert db.scalar(select(func.count()).select_from(ProviderMessage)) == 4


def test_everybody_asks_at_once(org, school, family):
    attempt = school.start(family)
    school.pay(attempt)
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(lambda i: planned(org, attempt) if i % 2 else school.state(family, attempt),
                      range(6)))  # fmt: skip
    assert entered(org) == (1, 1, 1)
    assert school.owner.account("Anu A")["balance"] == 100_000


def test_a_message_alone_is_not_a_payment(org, school, family):
    """Signed, but the provider says something else when it is asked."""
    attempt = school.start(family)
    order = attempt["checkout"]["fields"]["order_id"]
    school.send("payment.captured", "pay_invented", order)
    org.world.work()
    assert entered(org) == (0, 0, 0)
    found = school.state(family, attempt)
    assert found["status"] == "started" and found["receipt_id"] is None


def test_false_messages(org, school, family):
    attempt = school.start(family)
    order = attempt["checkout"]["fields"]["order_id"]
    school.pay(attempt)
    school.send("payment.captured", "pay_1", order, secret="guessed", status=400)
    org.world.work()
    assert entered(org) == (0, 0, 0)
    (event,) = org.events("payment_message.refused")
    assert event.result == "denied"
    unknown = "0199b2a0-0000-7000-8000-000000000000"
    assert org.browser().post(f"/provider-messages/{unknown}", content=b"{}").status_code == 404


def test_another_customers_account(org, school, world):
    """The secret of one school proves nothing to another."""
    other = Paying(world.org()).open()
    body, signature = invented.sign(other.message_secret, "payment.captured", "pay_1")
    school.send("", "", message=(body, signature), status=400)
    answer = other.org.browser().post(
        f"/provider-messages/{school.account_id}", content=body, headers={"X-Signature": signature}
    )
    assert answer.status_code == 404


def test_returning_proves_nothing(org, school, family):
    attempt = school.start(family)
    browser = org.browser()
    del browser.headers["Origin"]
    path = f"/payment-returns/{attempt['id']}"
    answer = browser.post(path, data={"razorpay_payment_id": "pay_1", "status": "paid"})
    assert answer.status_code == 303
    assert answer.headers["location"] == f"/family/pay/{attempt['student_id']}/{attempt['id']}"
    assert entered(org) == (0, 0, 0)
    school.pay(attempt, "pending")
    found = school.state(family, attempt)
    assert found["status"] == "started" and found["checkout"] is None  # being checked
    anu = school.owner.kids["Anu A"]
    dues = family.child(anu, "/fees")["dues"]
    assert [d["being_checked"] for d in dues] == [True, False]


def test_a_failed_payment_changes_nothing_and_can_be_repeated(org, school, family):
    attempt = school.start(family)
    school.pay(attempt, "failed")
    assert school.state(family, attempt)["status"] == "failed"
    assert school.owner.account("Anu A")["balance"] == 200_000
    again = school.start(family)
    school.confirm(again, school.pay(again))
    assert school.state(family, again)["status"] == "confirmed"
    # The bank changes its mind about the first one. The money is real, so it is kept.
    school.confirm(attempt, school.pay(attempt))
    account = school.owner.account("Anu A")
    assert account["balance"] == 0 and account["advance"] == 100_000
    assert school.state(family, attempt)["status"] == "confirmed"


def test_a_lost_connection(org, school, family):
    """Nobody returns and no message arrives. The timer finds the payment."""
    attempt = school.start(family)
    school.pay(attempt)
    planned(org, attempt)
    assert entered(org) == (1, 1, 1)


def test_the_provider_does_not_answer(org, school, family, monkeypatch):
    attempt = school.start(family)

    def silent(*_):
        raise ProviderUnavailable

    with monkeypatch.context() as patch:
        patch.setattr(invented.Invented, "payments_of", silent)
        patch.setattr(invented.Invented, "start_order", silent)
        planned(org, attempt)
        assert school.state(family, attempt)["checkout"] is None
        assert school.start(family, status=409)["code"] == "payment_running"
        assert school.start(family, again=True, status=503)["code"] == "provider_unavailable"
    with tenant_transaction(org.id) as db:
        waiting = select(func.count()).where(Job.kind == "check_payment", Job.status == "queued")
        assert db.scalar(waiting) == 2  # the first plan, and the one after this check
    assert family.child(school.owner.kids["Anu A"], "/fees")["open"] == 200_000


def test_keys_that_stopped_working(org, school, family, monkeypatch):
    def refused(*_):
        raise KeysRefused

    monkeypatch.setattr(invented.Invented, "start_order", refused)
    school.start(family, status=503)
    assert school.setup()["status"] == "unchecked"
    assert school.start(family, status=409)["code"] == "payment_off"


def test_paying_twice_is_warned_about(org, school, family):
    attempt = school.start(family)
    school.pay(attempt, "pending")
    assert school.start(family, status=409)["code"] == "payment_running"
    other = school.start(family, again=True)
    for one in (attempt, other):
        school.confirm(one, school.pay(one))
    account = school.owner.account("Anu A")
    assert account["balance"] == 0 and account["advance"] == 100_000
    # Other dues are not stopped by it. Leaving the provider's page does not count as paying.
    assert entered(org)[0] == 2


def test_leaving_the_providers_page(school, family):
    first = school.start(family)
    assert school.state(family, first)["checkout"] is not None  # can go on with the same order
    second = school.start(family)
    assert school.state(family, first)["status"] == "failed"
    assert school.state(family, second)["checkout"] is not None


def test_pressing_twice(org, school, family):
    one = school.start(family, key="the same key")
    two = school.start(family, key="the same key")
    assert one["id"] == two["id"]


def test_the_server_decides_the_amount(school, family):
    anu = school.owner.kids["Anu A"]
    assert school.start(family, expected=1, status=409)["code"] == "balance_changed"
    school.start(family, amount=50_000, status=422)
    due = family.child(anu, "/fees")["dues"][0]["id"]
    school.start(family, due_ids=[due, due], status=422)
    school.start(family, due_ids=["0199b2a0-0000-7000-8000-000000000000"], status=409)
    attempt = school.start(family, count=2)
    assert attempt["amount"] == 200_000


def test_part_payments(school, family):
    school.settings(part_payments=True, lowest_amount=50_000)
    shown = family.child(school.owner.kids["Anu A"], "/fees")
    assert shown["online"] and shown["lowest_amount"] == 50_000
    assert school.start(family, count=2, amount=49_999, status=422)["code"] == "below_lowest"
    school.start(family, count=2, amount=200_001, status=422)
    attempt = school.start(family, count=2, amount=130_000)
    school.confirm(attempt, school.pay(attempt))
    dues = family.child(school.owner.kids["Anu A"], "/fees")["dues"]
    assert [d["paid"] for d in dues] == [100_000, 30_000]


def test_dues_that_changed_meanwhile(school, family):
    attempt = school.start(family, count=2)
    school.cashier.pay("Anu A", 150_000)
    school.confirm(attempt, school.pay(attempt))
    account = school.owner.account("Anu A")
    assert account["balance"] == -150_000 and account["advance"] == 150_000
    receipt = school.state(family, attempt)["receipt_id"]
    content = family.child(school.owner.kids["Anu A"], f"/receipts/{receipt}")["content"]
    assert content["advance"] == 150_000 and content["lines"][0]["amount"] == 50_000


@pytest.mark.parametrize("changed", [{"amount": 99_999}, {"currency": "USD"}])
def test_another_amount_is_left_to_a_person(org, school, family, changed):
    attempt = school.start(family)
    number = school.pay(attempt, **changed)
    for _ in range(2):
        school.confirm(attempt, number)
    assert entered(org) == (0, 0, 0)
    (problem,) = school.problems(status="open")
    assert (problem["kind"], problem["full_name"]) == ("other_amount", "Anu A")
    assert problem["provider_number"] == number
    url = f"/payment-problems/{problem['id']}/close"
    body = {"version": 1, "note": "Asked the provider to return it"}
    school.head.call("POST", url, body, 403)
    done = school.cashier.call("POST", url, body)
    assert done["status"] == "done" and done["done_by"] == "Cara Cashier"
    school.confirm(attempt, number)
    assert school.problems(status="open") == []


def test_payment_is_turned_off_or_the_customer_suspended(world, org, school, family):
    one = school.start(family)
    school.settings(online=False)
    shown = family.child(school.owner.kids["Anu A"], "/fees")
    assert not shown["online"] and len(shown["dues"]) == 2
    assert school.start(family, status=409)["code"] == "payment_off"
    number = school.pay(one)
    address = school.setup()["message_address"].split("/api/v1")[1]
    url = f"/platform/organizations/{org.id}/suspend"
    answer = world.platform_admin().browser.post(url, json={"reason": "Contract ended"})
    assert answer.status_code == 200
    body, signature = invented.sign(
        school.message_secret, "payment.captured", number, one["checkout"]["fields"]["order_id"]
    )
    answer = org.browser().post(address, content=body, headers={"X-Signature": signature})
    assert answer.status_code == 200
    org.world.work()
    assert entered(org) == (1, 1, 1)


def test_an_attempt_ends_after_three_days(time, org, school, family):
    attempt = school.start(family)
    time.forward(hours=2)
    planned(org, attempt)
    with tenant_transaction(org.id) as db:
        assert db.get_one(PaymentAttempt, UUID(attempt["id"])).status == "failed"
    time.forward(days=3)
    planned(org, attempt)
    with tenant_transaction(org.id) as db:
        db.execute(update(PaymentAttempt).values(status="started", tried=True))
    planned(org, attempt)
    with tenant_transaction(org.id) as db:
        row = db.get_one(PaymentAttempt, UUID(attempt["id"]))
        assert (row.status, row.next_check_at) == ("expired", None)


def test_the_other_parent(school, org, family):
    """Sees the dues and receipts, but not the payment of the other (edge case)."""
    anu = school.owner.kids["Anu A"]
    other = {"relationship": "father", "guardian": {"full_name": "Ravi A", "phone": "9000013210"}}
    school.office.call("POST", f"/students/{anu['id']}/guardians", other, 201)
    father = school.office.family(anu, name="Ravi A")
    attempt = school.start(family)
    school.state(father, attempt, 404)
    assert school.start(father, status=409)["code"] == "payment_running"
    school.confirm(attempt, school.pay(attempt))
    school.state(father, attempt, 404)
    assert len(father.child(anu, "/fees")["receipts"]) == 1


def test_without_access_to_fees(school, family):
    anu = school.owner.kids["Anu A"]
    attempt = school.start(family)
    school.office.give(anu, fees=False)
    school.state(family, attempt, 404)
    body = {"due_ids": [attempt["id"]], "expected": 1}
    path = f"/family/children/{anu['id']}/payments"
    headers = {"Idempotency-Key": "a good long key"}
    assert family.browser.post(path, json=body, headers=headers).status_code == 404


def test_nothing_about_the_payer_is_kept(org, school, family):
    school.paid(family=family)
    with tenant_transaction(org.id) as db:
        for table in ("provider_messages", "online_payments", "payment_attempts"):
            names = db.scalars(
                text("SELECT column_name FROM information_schema.columns WHERE table_name = :t"),
                {"t": table},
            ).all()
            assert not [n for n in names if n in ("vpa", "email", "contact", "card", "body")]


def test_a_confirmed_attempt_cannot_change(org, school, family):
    attempt, _ = school.paid(family=family)
    with pytest.raises(Exception, match="payment_attempts"):
        with tenant_transaction(org.id) as db:
            db.execute(update(PaymentAttempt).values(amount=1))
    assert school.state(family, attempt)["amount"] == 100_000


@pytest.mark.parametrize("seed", range(6))
def test_any_order_of_events(org, school, family, seed):
    """Random events. Every payment that arrived is entered once, and accounts always add up."""
    chance = random.Random(seed)
    attempts, paid = [], {}
    for _ in range(25):
        what = chance.choice(["start", "pay", "pay", "message", "message", "state", "timer",
                              "false", "office", "fail"])  # fmt: skip
        if what == "start" and len(attempts) < 6:
            if family.child(school.owner.kids["Anu A"], "/fees")["open"]:
                attempts.append(school.start(family, again=True))
        elif what == "office":
            school.cashier.pay("Anu A", chance.choice([500, 30_000]))
        elif attempts:
            one = chance.choice(attempts)
            order = one["checkout"]["fields"]["order_id"]
            if what == "pay" and one["id"] not in paid:
                paid[one["id"]] = school.pay(one), one["amount"]
            elif what == "fail":
                school.pay(one, "failed")
            elif what == "message":
                school.confirm(one, paid.get(one["id"], ("pay_x", 0))[0])
            elif what == "false":
                school.send("payment.captured", "pay_x", order, secret="no", status=400)
            elif what == "state":
                school.state(family, one)
            elif what == "timer":
                planned(org, one)
    for one in attempts:
        planned(org, one)
    assert entered(org) == (len(paid),) * 3
    entries = school.owner.account("Anu A")["entries"]
    online = -sum(e["amount"] for e in entries if e["method"] == "online")
    assert online == sum(amount for _, amount in paid.values())
    numbers = [e["receipt_number"] for e in entries if e["kind"] == "payment"]
    assert len(set(numbers)) == len(numbers)
