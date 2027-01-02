"""Salaries worked out by hand (SC-004). The rates here are invented for the test."""

from datetime import date

import pytest

from erp.modules.hr.calculation import Part, Period, Rates, TooLittle, calculate


def rs(rupees: float) -> int:
    return round(rupees * 100)


RATES = Rates(
    fund={"employee_rate": 1200, "employer_rate": 1200, "limit": rs(15000), "rounding": "nearest"},
    insurance={"employee_rate": 75, "employer_rate": 325, "limit": rs(21000), "rounding": "up"},
    tax={"slabs": [{"from_amount": rs(10000), "amount": rs(150)},
                   {"from_amount": rs(20000), "amount": rs(200)}]},
)  # fmt: skip
NOTHING = Rates(
    fund={"employee_rate": 0, "employer_rate": 0},
    insurance={"employee_rate": 0, "employer_rate": 0},
    tax={"slabs": []},
)


def month(*parts: Part, first: int = 1, last: int = 30) -> list[Period]:
    return [Period(date(2027, 4, first), date(2027, 4, last), parts)]


def amounts(result) -> dict[str, int]:
    return {line.name: line.amount for line in result.lines}


def work(periods, rates=RATES, unpaid=0, divisor=30, **more):
    return calculate(
        month_days=30, divisor=divisor, periods=periods, unpaid=unpaid, rates=rates, **more
    )


def test_a_whole_month_with_every_deduction():
    basic, house = Part("Basic", True, True, rs(12000)), Part("House rent", True, False, rs(6000))
    result = work(month(basic, house))
    # Provident fund 12% of 12,000. Insurance 0.75% and 3.25% of 18,000, upwards.
    assert amounts(result) == {
        "Basic": rs(12000), "House rent": rs(6000), "@fund": rs(1440), "@insurance": rs(135),
        "@professional_tax": rs(150), "@fund_employer": rs(1440), "@insurance_employer": rs(585),
    }  # fmt: skip
    assert (result.gross, result.deductions, result.net) == (rs(18000), rs(1725), rs(16275))
    assert result.employer == rs(2025)


def test_two_days_without_pay():
    result = work(month(Part("Basic", True, True, rs(15000))), NOTHING, unpaid=200)
    assert amounts(result)["@unpaid"] == -rs(1000)
    assert (result.gross, result.days_paid, result.days_unpaid) == (rs(14000), 2800, 200)


def test_half_of_the_pay_at_least_is_wages_and_the_fund_has_a_limit():
    parts = Part("Basic", True, True, rs(8000)), Part("Other", True, False, rs(22000))
    result = work(month(*parts))
    # Wages are 8,000 of 30,000, so the base is 15,000, which is also the limit.
    assert amounts(result)["@fund"] == rs(1800)
    assert "@insurance" not in amounts(result)  # 30,000 is above the insurance limit
    assert amounts(result)["@professional_tax"] == rs(200)
    kept = work(month(*parts), insured_before=True)
    assert amounts(kept)["@insurance"] == rs(225)


def test_joining_in_the_middle_and_a_rise_in_the_month():
    low, high = Part("Basic", True, True, rs(9000)), Part("Basic", True, True, rs(12000))
    periods = [
        Period(date(2027, 4, 11), date(2027, 4, 20), [low]),
        Period(date(2027, 4, 21), date(2027, 4, 30), [high]),
    ]
    result = work(periods, NOTHING)
    assert amounts(result) == {"Basic": rs(7000)}  # 10 days of 9,000 and 10 of 12,000
    assert result.days_paid == 2000


def test_an_advance_takes_no_more_than_is_left():
    salary = month(Part("Basic", True, True, rs(5000)), Part("Loan", False, False, rs(1000)))
    result = work(salary, NOTHING, income_tax=rs(500), advance=rs(10000))
    assert amounts(result)["@advance"] == rs(3500)
    assert result.net == 0


def test_an_adjustment_either_way_and_deductions_above_the_pay():
    salary = month(Part("Basic", True, True, rs(5000)))
    more = work(salary, NOTHING, adjustment=rs(250), adjustment_reason="arrears")
    assert (more.gross, more.net) == (rs(5250), rs(5250))
    less = work(salary, NOTHING, adjustment=-rs(250))
    assert (less.gross, less.net) == (rs(5000), rs(4750))
    with pytest.raises(TooLittle):
        work(salary, NOTHING, income_tax=rs(6000))


def test_a_month_worked_not_at_all_costs_nothing():
    result = work(month(Part("Basic", True, True, rs(15000))), unpaid=3000)
    assert (result.gross, result.deductions, result.net) == (0, 0, 0)
