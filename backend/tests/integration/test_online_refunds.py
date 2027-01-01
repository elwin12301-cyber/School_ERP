"""Story 7: money that goes back the way it came (FR-025, FR-026, research R9)."""

import pytest
from sqlalchemy import select

from erp.adapters.payments import invented
from erp.adapters.payments.base import KeysRefused, ProviderRefused, ProviderUnavailable
from erp.core.tenancy import tenant_transaction
from erp.modules.payments import jobs
from erp.modules.payments.models import OnlineRefund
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


@pytest.fixture
def twice(school, family):
    """Paid by mistake twice: Rs 1,000 is an advance."""
    _, first = school.paid(family=family)
    school.cashier.pay("Anu A", 200_000)
    return first


def ask(school, amount, status=201, **extra):
    entries = school.cashier.account("Anu A")["entries"]
    entry = next(e for e in entries if e["method"] == "online" and e["kind"] == "payment")
    body = {"kind": "refund", "method": "online", "entry_id": entry["id"], "amount": amount}
    return school.cashier.ask("Anu A", status, **{**body, **extra})


def rows(org):
    with tenant_transaction(org.id) as db:
        return list(db.scalars(select(OnlineRefund).order_by(OnlineRefund.id)))


def check(org, planned=True):
    with tenant_transaction(org.id) as db:
        for row in db.scalars(select(OnlineRefund)).all():
            jobs.check_refund(db, {"refund_id": str(row.id), "planned": planned})


def provider(school, number, status):
    with invented.book(school.key) as data:
        data["refunds"][number]["status"] = status


def dispute(school, payment, status, amount=100_000, number="disp_1"):
    with invented.book(school.key) as data:
        data["disputes"][number] = {"payment": payment, "amount": amount, "status": status}
    school.send(f"payment.dispute.{status}", number)
    school.org.world.work()


def test_two_people_return_money(org, school, family, twice):
    request = ask(school, 60_000)
    assert request["summary"].startswith("Refund of the online payment")
    assert school.owner.numbers("Anu A")[2] == 100_000  # nothing happens before the approval
    school.cashier.decide(request, status=403)
    school.owner.decide(request)
    assert school.owner.numbers("Anu A") == (-40_000, 0, 40_000)
    org.world.work()
    (row,) = rows(org)
    assert row.status == "sent" and row.amount == 60_000
    (shown,) = family.child(school.owner.kids["Anu A"], "/fees")["refunds"]
    assert (shown["amount"], shown["status"]) == (60_000, "sent")
    provider(school, row.provider_refund_id, "done")
    school.send("refund.processed", row.provider_refund_id)
    org.world.work()
    assert rows(org)[0].status == "done"
    assert school.payments()[0]["refunded"] == 60_000
    for action in ("payment.refund_sent", "payment.refunded"):
        assert len(org.events(action)) == 1


def test_never_more_than_was_paid_or_is_free(org, school, twice):
    assert ask(school, 100_001, 409)["code"] == "more_than_advance"
    one, two = ask(school, 100_000), ask(school, 100_000)
    school.owner.decide(one)
    assert school.owner.decide(two, status=409)["code"] == "more_than_advance"
    org.world.work()
    assert len(rows(org)) == 1


def test_dues_move_to_the_money_of_the_office(school, twice):
    """The online payment had paid an instalment. The office money takes its place."""
    school.owner.decide(ask(school, 100_000))
    account = school.owner.account("Anu A")
    assert (account["balance"], account["advance"], account["dues"]) == (0, 0, [])


def test_money_used_for_dues_cannot_go_back(school, family):
    school.paid(family=family)
    assert ask(school, 1, 409)["code"] == "more_than_advance"


def test_online_money_does_not_leave_at_the_office(school, family):
    school.paid(count=2, family=family)
    charge = school.owner.entry("Anu A", "charge")
    school.owner.decide(school.cashier.ask("Anu A", kind="reversal", entry_id=charge["id"]))
    assert school.cashier.account("Anu A")["advance"] == 100_000
    cash = {"kind": "refund", "amount": 50_000, "method": "cash"}
    assert school.cashier.ask("Anu A", 409, **cash)["code"] == "use_refund"
    nothing = {"kind": "refund", "reason": "No payment named", "amount": 1, "method": "online"}
    url = f"/students/{school.owner.id('Anu A')}/fee-requests"
    school.owner.keyed(url, {**nothing, "entry_id": None}, 422)


def test_an_online_receipt_is_not_cancelled(school, family):
    school.paid(family=family)
    entry = school.owner.entry("Anu A", "payment")
    asked = school.cashier.ask("Anu A", 409, kind="reversal", entry_id=entry["id"])
    assert asked["code"] == "use_refund"


def test_a_lost_answer_does_not_send_twice(org, school, twice, monkeypatch):
    school.owner.decide(ask(school, 50_000))
    real = invented.Invented.refund

    def lost(self, *args):
        real(self, *args)
        raise ProviderUnavailable

    with monkeypatch.context() as patch:
        patch.setattr(invented.Invented, "refund", lost)
        check(org)
        check(org)
    assert rows(org)[0].status == "sending"
    check(org)
    (row,) = rows(org)
    assert row.status == "sent"
    with invented.book(school.key) as data:
        assert len(data["refunds"]) == 1


def test_wrong_keys_are_not_a_refusal(org, school, twice, monkeypatch):
    school.owner.decide(ask(school, 50_000))

    def refused(*_):
        raise KeysRefused

    monkeypatch.setattr(invented.Invented, "refund", refused)
    check(org)
    assert rows(org)[0].status == "sending"
    assert school.owner.numbers("Anu A")[2] == 50_000


@pytest.mark.parametrize("when", ["at once", "later"])
def test_the_provider_refuses(org, school, family, twice, monkeypatch, when):
    school.owner.decide(ask(school, 50_000))
    if when == "at once":

        def refused(*_):
            raise ProviderRefused

        monkeypatch.setattr(invented.Invented, "refund", refused)
        check(org)
    else:
        check(org)
        provider(school, rows(org)[0].provider_refund_id, "refused")
        check(org)
    check(org)
    assert rows(org)[0].status == "refused"
    assert school.owner.numbers("Anu A") == (-100_000, 0, 100_000)
    (problem,) = school.problems()
    assert problem["kind"] == "refund_refused" and problem["full_name"] == "Anu A"
    (shown,) = family.child(school.owner.kids["Anu A"], "/fees")["refunds"]
    assert shown["status"] == "refused"
    monkeypatch.undo()
    school.owner.decide(ask(school, 100_000))  # and can be asked for again


def test_a_chargeback_opens_the_dues(org, school, family):
    _, number = school.paid(family=family)
    dispute(school, number, "open")
    assert school.owner.account("Anu A")["balance"] == 100_000
    (problem,) = school.problems()
    assert (problem["kind"], problem["amount"]) == ("chargeback", 100_000)
    dispute(school, number, "lost")
    dispute(school, number, "lost")
    account = school.owner.account("Anu A")
    assert account["balance"] == 200_000 and account["advance"] == 0
    assert len(org.events("payment.chargeback")) == 1 and len(school.problems()) == 1
    assert family.child(school.owner.kids["Anu A"], "/fees")["refunds"] == []
    dispute(school, number, "won")
    account = school.owner.account("Anu A")
    assert account["balance"] == 100_000 and account["advance"] == 100_000
    assert len(org.events("payment.chargeback_won")) == 1


def test_a_chargeback_after_a_partial_refund(org, school, twice):
    school.owner.decide(ask(school, 60_000))
    dispute(school, twice, "lost")  # the bank asks for everything, Rs 400 is left
    assert sum(r.amount for r in rows(org)) == 100_000
    assert school.owner.account("Anu A")["balance"] == 0
    (problem,) = school.problems()
    assert problem["amount"] == 100_000


def test_a_chargeback_of_something_unknown(school):
    dispute(school, "pay_of_a_shop", "lost")
    (problem,) = school.problems()
    assert problem["kind"] == "chargeback" and problem["full_name"] is None


def test_a_refund_in_a_transfer(org, school, twice):
    school.owner.decide(ask(school, 60_000))
    org.world.work()
    number = rows(org)[0].provider_refund_id
    school.line("setl_1", "payment", twice, 100_000, charge=2_000)
    school.line("setl_1", "refund", number, -60_000)
    school.read_settlements()
    (found,) = school.cashier.get(school.url("settlements"))["items"]
    assert (found["refunds"], found["amount"], found["problems"]) == (60_000, 38_000, 0)
    lines = school.cashier.get(f"/settlements/{found['id']}")["lines"]
    assert {x["full_name"] for x in lines} == {"Anu A"}
