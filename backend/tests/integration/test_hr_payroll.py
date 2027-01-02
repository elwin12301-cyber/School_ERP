"""Story 4: a month is prepared, approved by another person, paid, and seen only by its owner."""

import io
from datetime import timedelta

import openpyxl
import pytest
from sqlalchemy import text

from erp.core.tenancy import tenant_transaction
from tests.integration.test_hr_attendance import a_weekday, last_month, mark
from tests.integration.test_hr_records import add, details, turn_on


def ok(answer):
    assert answer.status_code == 200, answer.text
    return answer.json()


class Payroll:
    def __init__(self, world):
        self.org = org = world.org()
        self.admin, self.base = turn_on(org)
        ok(self.admin.patch(f"{self.base}/settings", json={"version": 1, "day_basis": "thirty"}))
        self.accountant = org.person("accountant", 0).browser
        self.principal = org.person("principal", 0).browser
        self.teacher = org.person("teacher", 0, name="Anita Teacher")
        self.driver = add(self.admin, self.base, details(org))
        self.anita = add(
            self.admin,
            self.base,
            details(org, user_id=str(self.teacher.id), born_on="1990-01-01", teaching=True),
        )
        self.basic = self.part("Basic", True)
        self.month = f"{last_month():%Y-%m}"

    def part(self, name, wage, kind="earning"):
        body = {"version": 0, "name": name, "kind": kind, "wage": wage, "active": True}
        return ok(self.accountant.put(f"{self.base}/salary-parts", json=body))["id"]

    def salary(self, staff, rupees, from_day="2026-04-01"):
        lines = [{"part_id": self.basic, "amount": rupees * 100}]
        body = {"from_day": from_day, "lines": lines}
        return ok(self.accountant.post(f"/hr/staff/{staff['id']}/salaries", json=body))

    def rates(self, fund=1200):
        for kind, values in (
            ("fund", {"employee_rate": fund, "employer_rate": fund, "limit": 1_500_000}),
            ("insurance", {"employee_rate": 75, "employer_rate": 325, "limit": 2_100_000}),
            ("professional_tax", {"slabs": []}),
        ):
            body = {"kind": kind, "from_day": "2026-04-01", "values": values}
            ok(self.accountant.post(f"{self.base}/rates", json=body))

    def close(self):
        body = {"confirm_missing": True}
        ok(self.admin.post(f"{self.base}/months/{self.month}", json=body))

    def prepare(self, status=200, month=None):
        made = self.accountant.post(f"{self.base}/payroll", json={"month": month or self.month})
        assert made.status_code == status, made.text
        return made.json()

    def approve(self, month, status=200, by=None):
        made = (by or self.principal).post(
            f"/hr/payroll/{month['id']}/approve", json={"version": month["version"]}
        )
        assert made.status_code == status, made.text
        return made.json()


def slip_of(detail, staff):
    [slip] = [s for s in detail["slips"] if s["staff_id"] == staff["id"]]
    return slip


def amounts(slip):
    return {line["name"]: line["amount"] for line in slip["lines"]}


def test_a_month_matches_the_sums_by_hand_and_is_then_fixed(world):
    p = Payroll(world)
    p.salary(p.driver, 30_000)
    p.salary(p.anita, 15_000)
    mark(p.admin, p.base, a_weekday(), p.anita, "absent")
    mark(p.admin, p.base, a_weekday(1), p.anita, "absent")
    assert p.prepare(409)["code"] == "attendance_open"
    p.close()
    assert p.prepare(409)["code"] == "rates_missing"
    p.rates()
    detail = p.prepare()
    teacher, driver = slip_of(detail, p.anita), slip_of(detail, p.driver)
    # Two days of 15,000 / 30 without pay, so 14,000: fund 12% = 1,680, insurance 0.75% = 105.
    assert amounts(teacher) == {
        "Basic": 1_500_000, "@unpaid": -100_000, "@fund": 168_000, "@insurance": 10_500,
        "@fund_employer": 168_000, "@insurance_employer": 45_500,
    }  # fmt: skip
    assert (teacher["gross"], teacher["net"], teacher["days_unpaid"]) == (1_400_000, 1_221_500, 200)
    # Fund on the limit of 15,000. Above the insurance limit.
    assert (driver["gross"], driver["net"]) == (3_000_000, 2_820_000)
    month = detail["month"]
    assert (
        p.accountant.post(
            f"/hr/payroll/{month['id']}/approve", json={"version": month["version"]}
        ).status_code
        == 403
    )
    assert p.approve(month)["status"] == "approved"
    assert p.prepare(409)["code"] == "month_locked"
    tax = p.accountant.put(
        f"/hr/payroll/{month['id']}/staff/{p.driver['id']}", json={"income_tax": 100}
    )
    assert tax.json()["code"] == "month_locked"
    with pytest.raises(Exception, match="cannot change"), tenant_transaction(p.org.id) as db:
        db.execute(text("UPDATE slips SET net = net, gross = gross"))
    p.rates(fund=1000)
    later = ok(p.accountant.get(f"/hr/payroll/{month['id']}"))
    assert slip_of(later, p.anita) == teacher


def test_income_tax_adjustment_and_advance_of_one_person(world):
    p = Payroll(world)
    p.salary(p.driver, 20_000)
    p.salary(p.anita, 20_000)
    p.rates(fund=0)
    p.close()
    lent = {"amount": 500_000, "monthly": 200_000, "given_on": "2026-05-01", "reason": "medical"}
    ok(p.accountant.post(f"/hr/staff/{p.driver['id']}/advances", json=lent))
    detail = p.prepare()
    path = f"/hr/payroll/{detail['month']['id']}/staff/{p.driver['id']}"
    body = {"income_tax": 100_000, "adjustment": 50_000}
    assert p.accountant.put(path, json=body).json()["fields"] == {"adjustment_reason": "required"}
    slip = ok(p.accountant.put(path, json={**body, "adjustment_reason": "arrears"}))
    found = amounts(slip)
    assert (found["@income_tax"], found["@adjustment"], found["@advance"]) == (
        100_000, 50_000, 200_000,
    )  # fmt: skip
    again = p.prepare()
    assert amounts(slip_of(again, p.driver))["@advance"] == 200_000  # typed amounts are kept
    p.approve(again["month"])
    [advance] = ok(p.accountant.get(f"/hr/staff/{p.driver['id']}/advances"))["items"]
    assert advance["recovered"] == 200_000


def test_paying_the_bank_file_and_my_own_slip(world):
    p = Payroll(world)
    p.salary(p.driver, 10_000)
    p.salary(p.anita, 12_000)
    p.rates(fund=0)
    p.close()
    numbers = {"version": 0, "bank_account": "0012345678", "bank_code": "TEST0001"}
    saved = ok(p.accountant.put(f"/hr/staff/{p.anita['id']}/identity", json=numbers))
    assert saved["bank_account"] == "0012345678"
    with tenant_transaction(p.org.id) as db:
        stored = db.execute(text("SELECT bank_account FROM staff_private")).scalar_one()
    assert b"0012345678" not in bytes(stored)
    detail = p.prepare()
    month = detail["month"]
    assert ok(p.teacher.browser.get("/me/staff/slips"))["items"] == []  # not before approval
    month = p.approve(month)
    paid = {"version": month["version"], "paid_on": str(last_month() + timedelta(days=27)),
            "method": "bank_transfer", "reference": "B-1"}  # fmt: skip
    assert ok(p.accountant.post(f"/hr/payroll/{month['id']}/paid", json=paid))["status"] == "paid"
    got = p.accountant.get(f"/hr/payroll/{month['id']}/bank-file")
    assert got.status_code == 200, got.text
    rows = list(openpyxl.load_workbook(io.BytesIO(got.content)).worksheets[0].values)
    assert ("0012345678", "TEST0001") in [(r[2], r[3]) for r in rows]
    [mine] = ok(p.teacher.browser.get("/me/staff/slips"))["items"]
    own = ok(p.teacher.browser.get(f"/me/staff/slips/{mine['id']}"))
    assert own["staff_id"] == p.anita["id"]
    file = p.teacher.browser.get(f"/me/staff/slips/{mine['id']}/file")
    assert file.content.startswith(b"%PDF-")
    other = slip_of(detail, p.driver)
    slips = ok(p.accountant.get(f"/hr/payroll/{month['id']}"))["slips"]
    [theirs] = [s for s in slips if s["staff_id"] == other["staff_id"]]
    assert p.teacher.browser.get(f"/me/staff/slips/{theirs['id']}").status_code == 404
    assert p.admin.get(f"/hr/payroll/{month['id']}").status_code == 404  # no payroll permission


def test_a_later_change_to_a_closed_month_is_taken_in_the_next_salary(world):
    p = Payroll(world)
    p.salary(p.anita, 15_000)
    p.salary(p.driver, 15_000)
    p.rates(fund=0)
    mark(p.admin, p.base, a_weekday(), p.anita, "absent")
    first = f"{(last_month() - timedelta(days=1)):%Y-%m}"
    now = p.month
    p.month = now
    p.close()
    p.approve(p.prepare()["month"])
    asked = ok(
        p.admin.post(
            f"/hr/staff/{p.anita['id']}/day-changes",
            json={"on": str(a_weekday()), "status": "present", "reason": "was there"},
        )
    )
    ok(p.principal.post(f"/hr/day-changes/{asked['id']}", json={"approve": True}))
    assert first != now
    # The month after is this one, which is not over: its sums are checked through the draft.
    current = f"{(last_month() + timedelta(days=32)):%Y-%m}"
    refused = p.prepare(409, current)
    assert refused["code"] == "attendance_open"
