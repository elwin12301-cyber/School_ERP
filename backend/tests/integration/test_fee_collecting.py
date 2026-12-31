"""Story 3: collecting money and giving receipts (FR-007 to FR-012, SC-004)."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from erp.modules.fees import collecting
from tests.fee_api import Fees
from tests.student_api import day


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def desk(org):
    """The accountant at the fee office."""
    admin = Fees(org, org.person("school_administrator", 0)).school("Anu A", "Bala B")
    return admin.as_person(org.person("accountant", 0, name="Kiran Cashier"))


def test_a_partial_payment_then_the_rest(desk):
    first = desk.pay("Anu A", 30_050)
    assert first["number"] == "000001" and first["balance_after"] == 169_950
    assert first["amount_in_words"] == "Three hundred rupees and fifty paise only"
    assert first["lines"] == [{"fee_head": "Tuition", "instalment": "Part 1", "amount": 30_050}]
    second = desk.pay("Anu A", 169_950, "upi")
    assert second["number"] == "000002" and second["balance_after"] == 0
    assert [x["amount"] for x in second["lines"]] == [69_950, 100_000]
    assert desk.numbers("Anu A") == (0, 0, 0) and desk.account("Anu A")["dues"] == []
    assert first["collected_by"] == "Kiran Cashier"


def test_staff_may_choose_what_is_settled(desk):
    later = desk.account("Anu A")["dues"][1]
    chosen = [{"charge_id": later["charge_id"], "amount": 40_000}]
    receipt = desk.pay("Anu A", 40_000, allocations=chosen)
    assert receipt["lines"][0]["instalment"] == "Part 2"
    too_much = [{"charge_id": later["charge_id"], "amount": 60_001}]
    assert desk.pay("Anu A", 70_000, status=409, allocations=too_much)["code"] == "more_than_owed"


def test_extra_money_is_an_advance_that_is_used_when_staff_confirm(desk):
    receipt = desk.pay("Anu A", 250_000)
    assert receipt["advance"] == 50_000 and receipt["balance_after"] == -50_000
    assert desk.numbers("Anu A") == (-50_000, 0, 50_000)
    book = {"fee_head_id": desk.tuition["id"], "year_id": desk.year_["id"], "amount": 30_000}
    url = f"/students/{desk.id('Anu A')}"
    found = desk.keyed(f"{url}/fee-charges", {**book, "due_on": day(), "reason": "Lost book"})
    assert found["advance"] == 50_000 and found["dues"][0]["left"] == 30_000
    found = desk.keyed(f"{url}/fee-advance", {"amount": 30_000}, 200)
    assert found["dues"] == [] and found["advance"] == 20_000 and found["balance"] == -20_000
    assert desk.keyed(f"{url}/fee-advance", {"amount": 20_001}, 409)["code"] == "more_than_advance"


def test_a_family_pays_in_one_step_or_not_at_all(desk):
    def one(name, amount, balance=200_000):
        return {"student_id": desk.id(name), "amount": amount, "balance_seen": balance}

    body = {"payments": [one("Anu A", 100_000), one("Bala B", 50_000)], "method": "cash"}
    body["received_on"] = day()
    wrong = {**body, "payments": [one("Anu A", 100_000), one("Bala B", 50_000, 1)]}
    answer = desk.keyed("/fee-payments", wrong, 409)
    assert answer["code"] == "balance_changed" and answer["fields"]["item"] == "Bala B"
    assert desk.numbers("Anu A")[0] == 200_000
    receipts = desk.keyed("/fee-payments", body)
    assert [r["number"] for r in receipts] == ["000001", "000002"]
    assert [r["full_name"] for r in receipts] == ["Anu A", "Bala B"]


def test_saving_again_never_doubles(org, desk):
    for _ in range(3):  # the first answers never arrived
        receipt = desk.pay("Anu A", 10_000, key="one-and-the-same", seen=200_000)
        assert receipt["number"] == "000001"
    assert desk.numbers("Anu A")[0] == 190_000
    other = desk.pay("Anu A", 20_000, key="one-and-the-same", seen=200_000, status=409)
    assert other["code"] == "conflict"
    assert len(org.events("fee.collected")) == 1

    def again(_):
        return desk.pay("Bala B", 5_000, key="many-at-once-key", seen=200_000)["number"]

    with ThreadPoolExecutor(6) as pool:
        assert set(pool.map(again, range(6))) == {"000002"}
    assert desk.numbers("Bala B")[0] == 195_000


def test_two_collectors_at_once(org, desk):
    other = desk.as_person(org.person("accountant", 0))
    codes = []

    def pay(who):
        one = {"student_id": desk.id("Anu A"), "amount": 200_000, "balance_seen": 200_000}
        body = {"payments": [one], "method": "cash", "received_on": day()}
        headers = {"Idempotency-Key": f"collector-{id(who)}"}
        codes.append(who.browser.post("/fee-payments", json=body, headers=headers).status_code)

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(pay, (desk, other)))
    assert sorted(codes) == [201, 409] and desk.numbers("Anu A") == (0, 0, 0)


def test_receipt_numbers_have_no_gaps(org, desk, monkeypatch):
    """Many students at once, with some saves failing after the number was taken."""
    real, calls = collecting._receipt, []

    def sometimes(*args):
        row = real(*args)
        calls.append(1)
        if len(calls) % 3 == 0:
            raise RuntimeError
        return row

    monkeypatch.setattr(collecting, "_receipt", sometimes)
    numbers = []

    def pay(i):
        name = ("Anu A", "Bala B")[i % 2]
        for _ in range(30):
            balance = desk.account(name)["balance"]
            one = {"student_id": desk.id(name), "amount": 1_000, "balance_seen": balance}
            body = {"payments": [one], "method": "cash", "received_on": day()}
            answer = desk.browser.post(
                "/fee-payments", json=body, headers={"Idempotency-Key": f"number-{i:06}"}
            )
            if answer.status_code == 201:
                numbers.append(answer.json()[0]["number"])
                return

    with ThreadPoolExecutor(5) as pool:
        list(pool.map(pay, range(16)))
    assert sorted(numbers) == [f"{i:06}" for i in range(1, 17)]
    assert sum(desk.numbers(n)[0] for n in ("Anu A", "Bala B")) == 400_000 - 16_000


def test_what_is_refused(desk):
    assert desk.pay("Anu A", 1_000, seen=5, status=409)["code"] == "balance_changed"
    one = {"student_id": desk.id("Anu A"), "amount": 1_000, "balance_seen": 200_000}
    body = {"payments": [one], "method": "cash", "received_on": day()}
    for change in (
        {"received_on": day(1)},
        {"received_on": day(-400)},
        {"received_on": day(-60)},  # before the student joined
        {"method": "cheque"},
        {"payments": [one, one]},
        {"payments": [{**one, "amount": 0}]},
        {"card_number": "4111111111111111"},
    ):
        desk.keyed("/fee-payments", {**body, **change}, 422)
    assert desk.browser.post("/fee-payments", json=body).status_code == 422  # no identifier


def test_every_printing_after_the_first_is_a_copy(org, desk):
    receipt = desk.pay("Anu A", 1_000)
    url = f"/fee-receipts/{receipt['id']}"
    assert desk.get(url)["copies"] == 0
    assert [desk.call("POST", f"{url}/print")["copies"] for _ in range(2)] == [1, 2]
    change = {"version": desk.student(desk.id("Anu A"))["version"], "full_name": "New Name"}
    admin = desk.as_person(org.person("school_administrator", 0))
    admin.call("PATCH", f"/students/{desk.id('Anu A')}", {**change, "reason": "Married"})
    assert desk.get(url)["full_name"] == "Anu A"  # as it was when the money came
