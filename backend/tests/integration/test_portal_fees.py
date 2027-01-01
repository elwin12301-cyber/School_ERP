"""Story 3: dues and receipts (FR-008, FR-009, FR-011, FR-012)."""

import pytest

from tests.fee_api import Fees
from tests.portal_api import Portal, day


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def staff(org):
    found = Fees(org, org.person("school_administrator", 0))
    return found.school("Anu A", "Bala B")


@pytest.fixture
def cashier(staff):
    return staff.as_person(staff.org.person("accountant", 0, name="Cara Cashier"))


@pytest.fixture
def office(staff):
    found = Portal(staff.org, staff.person)
    found.notice()
    return found


def test_dues_match_the_account(staff, cashier, office):
    anu = staff.kids["Anu A"]
    family = office.family(anu)
    cashier.pay("Anu A", 130_000)
    shown, account = family.child(anu, "/fees"), cashier.account("Anu A")
    assert shown["open"] == account["balance"] == 70_000 and shown["advance"] == 0
    first, second = shown["dues"]
    assert first["name"] == "Tuition, Part 1" and first["due_on"] == day(-20)
    assert (first["paid"], first["open"], first["overdue"]) == (100_000, 0, False)
    assert (second["amount"], second["paid"], second["open"]) == (100_000, 30_000, 70_000)
    assert not shown["online"] and shown["lowest_amount"] is None
    home = family.child(anu)
    assert home["due"] == 70_000 and home["overdue"] == 0


def test_receipts_say_nothing_about_the_payer(org, staff, cashier, office):
    anu = staff.kids["Anu A"]
    family = office.family(anu)
    body = {
        "payments": [
            {"student_id": anu["id"], "amount": 250_000, "balance_seen": 200_000},
        ],
        "method": "cheque", "received_on": day(-1), "reference": "Private 777",
        "payer": "Private Father", "bank": "Private Bank",
    }  # fmt: skip
    (receipt,) = cashier.keyed("/fee-payments", body)
    found = family.child(anu, "/fees")
    assert found["advance"] == 50_000
    (line,) = found["receipts"]
    assert line == {
        "id": receipt["id"], "number": receipt["number"], "on": day(-1), "amount": 250_000,
        "method": "cheque", "cancelled": False,
    }  # fmt: skip
    one = family.child(anu, f"/receipts/{receipt['id']}")
    assert one["content"]["amount"] == 250_000 and one["content"]["advance"] == 50_000
    assert one["content"]["lines"] == receipt["lines"]
    assert "Private" not in str(found) + str(one)
    url = f"/family/children/{anu['id']}/receipts/{receipt['id']}/file"
    answer = family.browser.get(url)
    assert answer.status_code == 200 and answer.content[:5] == b"%PDF-"
    (event,) = org.events("receipt.downloaded")
    assert event.new_values["receipt"] == receipt["number"]


def test_a_cancelled_receipt_is_marked(staff, cashier, office):
    anu = staff.kids["Anu A"]
    family = office.family(anu)
    receipt = cashier.pay("Anu A", 100_000)
    asked = cashier.ask("Anu A", kind="reversal", entry_id=cashier.entry("Anu A", "payment")["id"])
    staff.as_person(staff.org.person("organization_administrator")).decide(asked)
    (line,) = family.child(anu, "/fees")["receipts"]
    assert line["cancelled"]
    one = family.child(anu, f"/receipts/{receipt['id']}")
    assert one["cancelled"] and "A good reason" not in str(one)


def test_without_access_to_fees(staff, cashier, office):
    anu = staff.kids["Anu A"]
    receipt = cashier.pay("Anu A", 1_000)
    family = office.family(anu)
    office.give(anu, fees=False)
    for rest in ("/fees", f"/receipts/{receipt['id']}", f"/receipts/{receipt['id']}/file"):
        family.child(anu, rest, 404)
    home = family.child(anu)  # dues hide nothing else, and are not mentioned
    assert home["due"] is None and home["overdue"] is None
    family.child(anu, "/results")
    family.child(anu, "/attendance")


def test_the_receipt_of_another_child(staff, cashier, office):
    receipt = cashier.pay("Bala B", 1_000)
    family = office.family(staff.kids["Anu A"])
    family.child(staff.kids["Anu A"], f"/receipts/{receipt['id']}", 404)
