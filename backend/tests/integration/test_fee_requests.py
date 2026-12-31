"""Stories 5 and 6: concessions, reversals, refunds and cheques (FR-013, FR-015 to FR-017)."""

import pytest

from tests.fee_api import Fees
from tests.student_api import day


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def admin(org):
    return Fees(org, org.person("school_administrator", 0)).school("Anu A", "Bala B")


@pytest.fixture
def desk(org, admin):
    return admin.as_person(org.person("accountant", 0))


@pytest.fixture
def head(org, admin):
    return admin.as_person(org.person("principal", 0))


def dues(person, name="Anu A"):
    return [d["charge_id"] for d in person.account(name)["dues"]]


def test_a_concession_needs_a_second_person(org, admin, desk, head):
    body = {"kind": "concession", "concession_kind_id": admin.kind(), "charge_ids": dues(desk)}
    asked = desk.ask("Anu A", percent=50, **body)
    assert asked["amount"] == 100_000 and asked["status"] == "waiting" and not asked["may_decide"]
    assert desk.numbers("Anu A")[0] == 200_000 and desk.account("Anu A")["waiting_requests"] == 1
    assert desk.browser.post(
        f"/fee-requests/{asked['id']}/decision", json={"version": 1, "approve": True}
    ).status_code == 403  # fmt: skip
    (shown,) = head.get(f"/schools/{admin.school_id}/fee-requests?status=waiting")["items"]
    assert shown["may_decide"] and shown["summary"] == "Scholarship: 50% off Tuition"
    done = head.decide(shown)
    assert done["status"] == "approved" and desk.numbers("Anu A") == (100_000, 50_000, 0)
    entries = desk.account("Anu A")["entries"]
    assert [e["amount"] for e in entries] == [-50_000, -50_000, 100_000, 100_000]
    head.decide(shown, status=409)
    assert org.events("fee.approved")[0].new_values["amount"] == 100_000


def test_even_an_administrator_cannot_approve_their_own_request(org, admin):
    body = {"kind": "concession", "concession_kind_id": admin.kind(), "charge_ids": dues(admin)}
    asked = admin.ask("Anu A", amount=10_000, **body)
    answer = admin.decide(asked, status=403)
    assert answer["code"] == "own_request" and admin.numbers("Anu A")[0] == 200_000
    other = admin.as_person(org.person("school_administrator", 0))
    answer = other.decide(asked, approve=False, status=422)
    assert answer["code"] == "reason_required"
    assert other.decide(asked, approve=False, note="Not this year")["status"] == "refused"
    assert admin.numbers("Anu A")[0] == 200_000


def test_a_concession_for_later_charges(admin, desk, head):
    first = dues(desk)[:1]
    body = {"kind": "concession", "concession_kind_id": admin.kind(), "charge_ids": first}
    asked = desk.ask("Anu A", percent=25, later_charges=True, until=day(90), **body)
    head.decide(asked)
    assert desk.numbers("Anu A")[0] == 175_000
    url = f"/students/{desk.id('Anu A')}/fee-charges"
    book = {"fee_head_id": desk.tuition["id"], "year_id": desk.year_["id"], "amount": 10_000}
    found = desk.keyed(url, {**book, "due_on": day(80), "reason": "Extra classes"})
    assert found["balance"] == 185_000  # single charges are given in full
    late = admin.year("Next", day(201), day(500))
    assert late


def test_later_charges_of_the_plan_get_the_concession(org, admin, desk, head):
    kid = admin.add("Chitra C", section_id=admin.a["id"])
    admin.kids["Chitra C"] = desk.kids["Chitra C"] = kid
    admin.charge(student_ids=[kid["id"]], instalment_ids=[admin.parts[0]["id"]])
    body = {"kind": "concession", "concession_kind_id": admin.kind()}
    asked = desk.ask(
        "Chitra C", percent=10, later_charges=True, charge_ids=dues(desk, "Chitra C"), **body
    )
    head.decide(asked)
    admin.charge()
    assert desk.numbers("Chitra C")[0] == 180_000


def test_a_concession_on_a_paid_instalment_frees_the_money(admin, desk, head):
    ids = dues(desk)
    desk.pay("Anu A", 200_000)
    body = {"kind": "concession", "concession_kind_id": admin.kind(), "charge_ids": ids[:1]}
    head.decide(desk.ask("Anu A", amount=30_000, **body))
    assert desk.numbers("Anu A") == (-30_000, 0, 30_000)
    assert desk.ask("Anu A", amount=70_001, status=409, **body)["code"] == "more_than_owed"
    desk.ask("Anu A", percent=10, amount=5, status=422, **body)
    desk.ask("Anu A", percent=10, status=422, **{**body, "charge_ids": []})


def test_cancelling_a_wrong_receipt(org, desk, head):
    receipt = desk.pay("Anu A", 120_000)
    entry = desk.entry("Anu A", "payment")
    asked = desk.ask("Anu A", kind="reversal", entry_id=entry["id"])
    assert asked["amount"] == 120_000
    assert desk.ask("Anu A", kind="reversal", entry_id=entry["id"], status=409)
    assert not desk.get(f"/fee-receipts/{receipt['id']}")["cancelled"]
    head.decide(asked)
    shown = desk.get(f"/fee-receipts/{receipt['id']}")
    assert shown["cancelled"] and shown["cancel_reason"] == "A good reason"
    assert desk.numbers("Anu A") == (200_000, 100_000, 0)
    assert desk.pay("Anu A", 1_000)["number"] == "000002"  # the first number is not used again
    assert len(desk.account("Anu A")["entries"]) == 5


def test_a_wrong_charge_can_be_reversed_and_made_again(admin, desk, head):
    entry = desk.entry("Anu A", "charge")
    desk.pay("Anu A", 200_000)
    head.decide(desk.ask("Anu A", kind="reversal", entry_id=entry["id"]))
    assert desk.numbers("Anu A") == (-100_000, 0, 100_000)
    assert admin.charge()["charges"] == 1
    assert desk.numbers("Anu A") == (0, 0, 100_000)


def test_refunds_never_exceed_the_advance(org, desk, head):
    refund = {"kind": "refund", "method": "cash"}
    assert desk.ask("Anu A", amount=1, status=409, **refund)["code"] == "more_than_advance"
    desk.pay("Anu A", 250_000)
    first = desk.ask("Anu A", amount=40_000, **refund)
    second = desk.ask("Anu A", amount=40_000, **refund)
    head.decide(first)
    assert head.decide(second, status=409)["code"] == "more_than_advance"
    assert desk.numbers("Anu A") == (-10_000, 0, 10_000)
    day_ = desk.get(f"/schools/{desk.school_id}/my-fee-day")
    assert day_["refunds"] == 40_000 and day_["expected_cash"] == 210_000
    withdrawn = desk.call("POST", f"/fee-requests/{second['id']}/withdraw")
    assert withdrawn["status"] == "withdrawn"
    receipt = desk.entry("Anu A", "payment")
    asked = desk.ask("Anu A", kind="reversal", entry_id=receipt["id"])
    head.decide(asked, status=409)  # part of that money has already left the school


def test_cheques(org, admin, desk):
    settings = f"/schools/{admin.school_id}/fee-settings"
    admin.call(
        "PATCH",
        settings,
        {"version": admin.get(settings)["version"], "cheque_return_charge": 25_000},
    )
    desk.pay("Anu A", 100_000, "cheque")
    entry = desk.entry("Anu A", "payment")
    assert entry["cleared"] is False
    url = f"/fee-entries/{entry['id']}/cheque"
    found = desk.call("POST", url, {"result": "returned", "on": day(), "charge_return": True})
    assert found["balance"] == 225_000 and found["entries"][0]["fee_head"] == "Returned cheque"
    desk.refused("POST", url, {"result": "cleared", "on": day()}, 409, "already_decided")
    desk.pay("Bala B", 100_000, "cheque")
    entry = desk.entry("Bala B", "payment")
    done = {"result": "cleared", "on": day()}
    desk.call("POST", f"/fee-entries/{entry['id']}/cheque", done)
    assert desk.entry("Bala B", "payment")["cleared"] is True
    desk.pay("Bala B", 1_000)
    cash = desk.entry("Bala B", "payment")
    desk.refused("POST", f"/fee-entries/{cash['id']}/cheque", done, 409, "status_conflict")


def test_a_student_who_left_can_still_pay(admin, desk):
    stay = admin.student(admin.id("Anu A"))["admissions"][0]
    body = {"version": stay["version"], "last_day": day(-1), "reason": "moved_away"}
    admin.call("POST", f"/admissions/{stay['id']}/leaving", body)
    assert desk.numbers("Anu A")[0] == 200_000
    desk.pay("Anu A", 200_000)
    assert desk.numbers("Anu A") == (0, 0, 0)
