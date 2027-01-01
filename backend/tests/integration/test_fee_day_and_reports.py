"""Stories 4, 7 and 8: overdue dues, closing the day, reports and late fees."""

import io
import random
import re

import openpyxl
import pytest

from tests.fee_api import Fees
from tests.student_api import day


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def admin(org):
    return Fees(org, org.person("school_administrator", 0)).school("Anu A", "Bala B", "Chitra C")


@pytest.fixture
def desk(org, admin):
    return admin.as_person(org.person("accountant", 0))


def test_the_overdue_list(org, admin, desk):
    desk.pay("Anu A", 40_000)
    desk.pay("Bala B", 100_000)
    url = f"/campuses/{admin.campuses[0]}/overdue-fees"
    found = desk.get(url)
    rows = {r["full_name"]: r for r in found["students"]}
    assert set(rows) == {"Anu A", "Chitra C"} and found["total"] == 160_000
    assert rows["Anu A"]["overdue"] == 60_000 and rows["Anu A"]["balance"] == 160_000
    assert rows["Anu A"]["oldest_due_on"] == day(-20)
    assert rows["Anu A"]["main_contact"]["phone"] == "+919876543210"
    for name in ("Anu A", "Chitra C"):
        assert desk.account(name)["overdue"] == rows[name]["overdue"]
    call = {"result": "reached", "note": "Will pay on Monday", "promised_on": day(3)}
    desk.call("POST", f"/students/{desk.id('Anu A')}/fee-follow-ups", call, 201)
    again = {r["full_name"]: r for r in desk.get(f"{url}?class_id={admin.item['id']}")["students"]}
    assert again["Anu A"]["promised_on"] == day(3) and len(again) == 2
    assert desk.get(f"/students/{desk.id('Anu A')}/fee-follow-ups")[0]["note"] == call["note"]
    data = desk.browser.get(f"{url}/file").content
    sheet = openpyxl.load_workbook(io.BytesIO(data)).worksheets[0]
    assert {row[0]: row[3] for row in sheet.iter_rows(min_row=2, values_only=True)} == {
        "Anu A": 600,
        "Chitra C": 1000,
    }


def test_nobody_else_sees_fees(org, admin):
    student = admin.id("Anu A")
    paths = [
        f"/students/{student}/fees",
        f"/campuses/{admin.campuses[0]}/overdue-fees",
        f"/schools/{admin.school_id}/fee-requests",
        f"/schools/{admin.school_id}/fee-report?from={day(-1)}&to={day()}&group=day",
    ]
    teacher = org.person("teacher", 0)
    admin.assign(admin.a, teacher, day(-1))
    for person in (teacher, org.person("librarian", 0), org.person("transport_staff", 0)):
        for path in paths:
            assert person.browser.get(path).status_code == 403
    own = admin.as_person(teacher)
    shown = own.browser.get(f"/students/{student}").text.lower()
    assert "fee" not in re.sub(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", "", shown)
    elsewhere = admin.as_person(org.person("accountant", 0, 1))
    elsewhere.get(paths[0], 404)
    reader = admin.as_person(org.person(org.custom_role("audit.view"), 0))
    shown = reader.browser.get("/audit-events?limit=100").text
    assert "fee.charged" in shown and "200000" not in shown and "Anu A" not in shown


def test_closing_the_day(org, admin, desk):
    desk.pay("Anu A", 100_000)
    desk.pay("Bala B", 50_000, "upi")
    url = f"/schools/{admin.school_id}/my-fee-day"
    found = desk.get(url)
    assert found["expected_cash"] == 100_000 and not found["closed"]
    assert {t["method"]: t["amount"] for t in found["totals"]} == {"cash": 100_000, "upi": 50_000}
    body = {"on": day(), "expected_cash": 100_000, "counted_cash": 90_000}
    desk.refused("POST", f"{url}/close", {**body, "expected_cash": 5}, 409, "balance_changed")
    desk.refused("POST", f"{url}/close", body, 422, "reason_required")
    closed = desk.call("POST", f"{url}/close", {**body, "note": "Wrong change given"})
    assert closed["difference"] == -10_000 and closed["closed"]
    desk.refused("POST", f"{url}/close", {**body, "note": "xxx"}, 409, "day_closed")
    assert desk.pay("Chitra C", 1_000, status=409)["code"] == "day_closed"
    other = admin.as_person(org.person("accountant", 0))
    other.pay("Chitra C", 1_000)  # only this person's day is closed
    assert other.get(url)["expected_cash"] == 1_000


def test_reports_always_match_the_receipts(org, admin, desk):
    chance = random.Random(5)
    receipts = []
    for _ in range(12):
        name = chance.choice(("Anu A", "Bala B", "Chitra C"))
        method = chance.choice(("cash", "upi", "cheque"))
        receipts.append((desk.pay(name, chance.randrange(1, 90_000), method), name))
    head = admin.as_person(org.person("principal", 0))
    name = receipts[0][1]
    wrong = desk.entry(name, "payment")
    head.decide(desk.ask(name, kind="reversal", entry_id=wrong["id"]))
    total = sum(r["amount"] for r, _ in receipts)
    base = f"/schools/{admin.school_id}/fee-report"
    for group in ("day", "method", "fee_head", "class", "collector"):
        found = head.get(f"{base}?from={day(-3)}&to={day()}&group={group}")
        assert found["collected"] == total == sum(r["amount"] for r in found["rows"]), group
        assert found["returned"] == -wrong["amount"]
        assert found["net"] == total + wrong["amount"]
    balances = sum(desk.numbers(n)[0] for n in ("Anu A", "Bala B", "Chitra C"))
    assert balances == 600_000 - found["net"]
    answer = head.browser.get(f"{base}/file?from={day()}&to={day()}")
    rows = list(openpyxl.load_workbook(io.BytesIO(answer.content)).worksheets[0].iter_rows(
        min_row=2, values_only=True))  # fmt: skip
    assert [r[0] for r in rows] == [f"{i:06}" for i in range(1, 13)]
    assert round(sum(r[8] for r in rows) * 100) == total
    assert [r[11] for r in rows].count("Cancelled") == 1
    head.get(f"{base}?from={day()}&to={day(-1)}&group=day", 422)


def test_late_fees_are_suggested_and_never_added_silently(org, admin, desk):
    url = f"/schools/{admin.school_id}/fee-settings"
    assert all(d["late_fee"] == 0 for d in desk.account("Anu A")["dues"])

    def rule(grace):
        body = {"days_of_grace": grace, "per": "once", "amount": 5_000, "maximum": None}
        version = admin.get(url)["version"]
        admin.call("PATCH", url, {"version": version, "late_rule": body})

    rule(20)  # due 20 days ago: still within the days of grace
    assert desk.account("Anu A")["dues"][0]["late_fee"] == 0
    rule(19)
    first, second = desk.account("Anu A")["dues"]
    assert first["late_fee"] == 5_000 and second["late_fee"] == 0
    assert desk.numbers("Anu A")[0] == 200_000
    answer = desk.pay("Anu A", 105_000, status=422)
    assert answer["fields"] == {"late_fee_left_out": "required"}
    late = [{"charge_id": first["charge_id"], "amount": 5_000}]
    receipt = desk.pay("Anu A", 105_000, late_fees=late)
    assert {x["fee_head"]: x["amount"] for x in receipt["lines"]} == {
        "Late fee": 5_000,
        "Tuition": 100_000,
    }
    assert desk.numbers("Anu A") == (100_000, 0, 0)
    desk.pay("Bala B", 100_000, late_fee_left_out="The bank was closed")
    assert desk.numbers("Bala B")[0] == 100_000
    report = f"/schools/{admin.school_id}/fee-report?from={day()}&to={day()}&group=day"
    assert desk.get(report)["late_fees_left_out"] == 5_000
    too_high = [{"charge_id": desk.account("Chitra C")["dues"][0]["charge_id"], "amount": 5_001}]
    desk.pay("Chitra C", 105_001, status=422, late_fees=too_high)
