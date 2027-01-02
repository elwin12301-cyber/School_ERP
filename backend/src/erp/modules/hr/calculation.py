"""The sums of a salary. No database access, so that they can be checked by hand (research R3).

Amounts are whole paise, days are hundredths and rates are hundredths of a percent. Nothing here is
a legal figure: every rate and limit is what the school confirmed (FR-011). Names that begin with
"@" are lines the system adds; the others are the school's own salary parts.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any


@dataclass(frozen=True)
class Part:
    name: str
    earning: bool
    wage: bool  # counts for the wage base of the provident fund
    amount: int  # for a whole month


@dataclass(frozen=True)
class Period:
    """The days of a month on which one salary was in force and the person was employed."""

    first: date
    last: date
    parts: Sequence[Part]


@dataclass(frozen=True)
class Rates:
    fund: dict[str, Any]
    insurance: dict[str, Any]
    tax: dict[str, Any]


@dataclass(frozen=True)
class Line:
    name: str
    kind: str  # earning, deduction or employer
    amount: int
    basis: str | None = None


@dataclass(frozen=True)
class Result:
    lines: list[Line]
    gross: int
    deductions: int
    net: int
    employer: int
    days_paid: int
    days_unpaid: int


class TooLittle(Exception):
    """The deductions are more than the pay."""


def share(amount: int, part: int, whole: int) -> int:
    """`amount` times part over whole, halves rounded up."""
    return (2 * amount * part + whole) // (2 * whole)


def rupees(amount: int, rounding: str) -> int:
    """To a whole rupee: nearest, or upwards."""
    return (amount + (99 if rounding == "up" else 50)) // 100 * 100


def money(paise: int) -> str:
    return f"{paise // 100}.{paise % 100:02d}"


def percent(rate: int) -> str:
    return f"{rate / 100:g}%"


def _contribution(base: int, rates: dict[str, Any], side: str) -> Line:
    rate = int(rates[f"{side}_rate"])
    amount = rupees(share(base, rate, 10_000), rates.get("rounding", "nearest"))
    return Line("", "deduction", amount, f"{percent(rate)} × {money(base)}")


def calculate(
    *,
    month_days: int,
    divisor: int,
    periods: Sequence[Period],
    unpaid: int,
    rates: Rates,
    insured_before: bool = False,
    income_tax: int = 0,
    adjustment: int = 0,
    adjustment_reason: str | None = None,
    advance: int = 0,
) -> Result:
    # Earnings and the school's own deductions, by the days each salary was in force.
    sums: dict[tuple[str, bool, bool], int] = {}
    employed = 0
    for period in periods:
        days = (period.last - period.first) // timedelta(days=1) + 1
        employed += days
        for part in period.parts:
            key = (part.name, part.earning, part.wage)
            sums[key] = sums.get(key, 0) + part.amount * days
    earnings = [(n, w, share(v, 1, month_days)) for (n, e, w), v in sums.items() if e]
    own = [(n, share(v, 1, month_days)) for (n, e, _), v in sums.items() if not e]
    lines = [Line(n, "earning", v) for n, _, v in earnings]
    earned = sum(v for _, _, v in earnings)
    waged = sum(v for _, w, v in earnings if w)

    # Days without pay, at the salary of the last days worked. A later change of a closed month
    # can make this negative, which gives money back.
    whole = sum(p.amount for p in periods[-1].parts if p.earning) if periods else 0
    lost = share(whole, abs(unpaid), divisor * 100)
    lost = min(lost, earned) if unpaid >= 0 else -lost
    if lost:
        basis = f"{abs(unpaid) / 100:g} × {money(whole)} / {divisor}"
        lines.append(Line("@unpaid", "earning", -lost, basis))
        if earned:
            waged -= share(waged, lost, earned)
    total = earned - lost

    # The wage base: what is left out of wages may not be more than half of all pay.
    base = max(waged, total - total // 2)
    limit = rates.fund.get("limit")
    capped = min(base, int(limit)) if limit else base
    fund = _contribution(capped, rates.fund, "employee")
    fund_employer = _contribution(capped, rates.fund, "employer")

    covered_to = rates.insurance.get("limit")
    covered = insured_before or not covered_to or whole <= int(covered_to)
    deductions: list[Line] = []
    employer: list[Line] = []
    if fund.amount:
        deductions.append(Line("@fund", "deduction", fund.amount, fund.basis))
    if fund_employer.amount:
        employer.append(Line("@fund_employer", "employer", fund_employer.amount, fund.basis))
    if covered:
        ours = _contribution(total, rates.insurance, "employee")
        theirs = _contribution(total, rates.insurance, "employer")
        if ours.amount:
            deductions.append(Line("@insurance", "deduction", ours.amount, ours.basis))
        if theirs.amount:
            employer.append(Line("@insurance_employer", "employer", theirs.amount, theirs.basis))

    slabs = sorted(rates.tax.get("slabs") or [], key=lambda s: s["from_amount"])
    tax = 0
    for slab in slabs:
        if total > 0 and total >= slab["from_amount"]:
            tax = slab["amount"]
    if tax:
        deductions.append(Line("@professional_tax", "deduction", tax))

    deductions += [Line(n, "deduction", v) for n, v in own if v]
    if income_tax:
        deductions.append(Line("@income_tax", "deduction", income_tax))
    if adjustment > 0:
        lines.append(Line("@adjustment", "earning", adjustment, adjustment_reason))
        total += adjustment
    elif adjustment < 0:
        deductions.append(Line("@adjustment", "deduction", -adjustment, adjustment_reason))

    left = total - sum(d.amount for d in deductions)
    if left < 0 or total < 0:
        raise TooLittle
    taken = min(max(advance, 0), left)
    if taken:
        deductions.append(Line("@advance", "deduction", taken))
    taken_away = sum(d.amount for d in deductions)
    return Result(
        lines=lines + deductions + employer,
        gross=total,
        deductions=taken_away,
        net=total - taken_away,
        employer=sum(e.amount for e in employer),
        days_paid=max(employed * 100 - unpaid, 0),
        days_unpaid=unpaid,
    )
