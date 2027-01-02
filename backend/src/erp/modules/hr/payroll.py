"""Preparing a month, approving it, paying it, and the salary slips (Story 4).

A draft is worked out again as often as wanted. An approved month is never changed: the database
refuses it too. One person prepares and another approves, who is not paid by that month.
"""

from datetime import date, timedelta
from typing import Any, cast
from uuid import UUID, uuid7

from sqlalchemy import delete, func, select

from erp.adapters import pdf, spreadsheet
from erp.core import clock
from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.audit.public import Event
from erp.modules.hr import attendance, reach
from erp.modules.hr import pay_setup as setup
from erp.modules.hr import schemas as s
from erp.modules.hr.calculation import Part, Period, Rates, Result, TooLittle, calculate, money
from erp.modules.hr.models import (
    MonthInput,
    PayrollMonth,
    Slip,
    Staff,
    StaffDayChange,
    StaffPrivate,
)
from erp.modules.hr.records import record, today
from erp.modules.hr.settings import check_version
from erp.modules.organizations import public as organizations

KINDS = ("fund", "insurance", "professional_tax")
# The lines the system adds, as they are printed on a slip.
PRINTED = {
    "@unpaid": "Days without pay",
    "@fund": "Provident fund",
    "@fund_employer": "Provident fund, paid by the school",
    "@insurance": "State insurance",
    "@insurance_employer": "State insurance, paid by the school",
    "@professional_tax": "Professional tax",
    "@income_tax": "Income tax",
    "@adjustment": "Adjustment",
    "@advance": "Advance taken back",
}


def _event(ctx: Context, action: str, month: PayrollMonth, **values: Any) -> None:
    ctx.record(
        Event(
            action, "success", "payroll_month", month.id, month.school_id,
            new={"month": f"{month.month:%Y-%m}", **values},
        )
    )  # fmt: skip


def _slips(ctx: Context, month_id: UUID) -> list[tuple[Slip, Staff]]:
    query = (
        select(Slip, Staff)
        .join(Staff, Staff.id == Slip.staff_id)
        .where(Slip.month_id == month_id)
        .order_by(Staff.search_name, Staff.id)
    )
    return list(ctx.db.execute(query).tuples())


def _slip(row: Slip, staff: Staff, month: date) -> s.Slip:
    return s.Slip(
        id=row.id,
        staff_id=staff.id,
        full_name=staff.full_name,
        employee_number=staff.employee_number,
        month=f"{month:%Y-%m}",
        days_paid=row.days_paid,
        days_unpaid=row.days_unpaid,
        lines=[s.SlipLine.model_validate(line) for line in row.lines],
        gross=row.gross,
        deductions=row.deductions,
        net=row.net,
    )


def _month(ctx: Context, row: PayrollMonth, who: dict[UUID, str]) -> s.PayMonth:
    totals = select(func.sum(Slip.gross), func.sum(Slip.net)).where(Slip.month_id == row.id)
    gross, net = ctx.db.execute(totals).tuples().one()
    return s.PayMonth(
        id=row.id,
        month=f"{row.month:%Y-%m}",
        status=cast(Any, row.status),
        prepared_by=who.get(row.prepared_by, ""),
        approved_by=who.get(row.approved_by) if row.approved_by else None,
        paid_on=row.paid_on,
        method=row.method,
        reference=row.reference,
        gross=int(gross or 0),
        net=int(net or 0),
        version=row.version,
    )


def _who(ctx: Context, rows: list[PayrollMonth]) -> dict[UUID, str]:
    ids = {r.prepared_by for r in rows} | {r.approved_by for r in rows if r.approved_by}
    return setup.names(ctx, ids)


def months(ctx: Context, school_id: UUID) -> s.PayMonths:
    setup.school(ctx, school_id, setup.PREPARE, setup.APPROVE)
    query = select(PayrollMonth).where(PayrollMonth.school_id == school_id)
    rows = list(ctx.db.scalars(query.order_by(PayrollMonth.month.desc()).limit(36)))
    who = _who(ctx, rows)
    return s.PayMonths(items=[_month(ctx, r, who) for r in rows])


def _found(ctx: Context, month_id: UUID, *codes: str) -> PayrollMonth:
    row = ctx.db.get(PayrollMonth, month_id)
    if row is None:
        raise not_found()
    setup.school(ctx, row.school_id, *codes)
    return row


def _detail(ctx: Context, row: PayrollMonth, skipped: list[str] | None = None) -> s.PayMonthDetail:
    slips = _slips(ctx, row.id)
    if skipped is None:
        paid = {staff.id for _, staff in slips}
        skipped = (
            [p.full_name for p in _employed(ctx, row.school_id, row.month) if p.id not in paid]
            if row.status == "draft"
            else []
        )
    return s.PayMonthDetail(
        month=_month(ctx, row, _who(ctx, [row])),
        slips=[_slip(slip, staff, row.month) for slip, staff in slips],
        skipped=skipped,
    )


def view(ctx: Context, month_id: UUID) -> s.PayMonthDetail:
    return _detail(ctx, _found(ctx, month_id, setup.PREPARE, setup.APPROVE))


# Preparing


def _last(month: date) -> date:
    return date(month.year + month.month // 12, month.month % 12 + 1, 1) - timedelta(days=1)


def _employed(ctx: Context, school_id: UUID, month: date) -> list[Staff]:
    campuses = [
        c for c, school in ctx.grants.hierarchy.campus_schools.items() if school == school_id
    ]
    return attendance.employed(ctx, school_id, campuses, month, _last(month))


def _periods(ctx: Context, staff: Staff, month: date, parts: dict[str, Any]) -> list[Period]:
    """The stretches of the month with one salary each."""
    first = max(month, staff.joined_on)
    last = min(_last(month), staff.left_on or _last(month))
    rows = setup.salaries_of(ctx, staff.id)
    starts = sorted({first} | {r.from_day for r in rows if first < r.from_day <= last})
    result = []
    for i, start in enumerate(starts):
        end = starts[i + 1] - timedelta(days=1) if i + 1 < len(starts) else last
        found = [r for r in rows if r.from_day <= start]
        if not found:
            continue
        amounts = [
            Part(
                parts[line["part_id"]].name,
                parts[line["part_id"]].kind == "earning",
                parts[line["part_id"]].wage,
                line["amount"],
            )
            for line in found[-1].lines
        ]
        result.append(Period(start, end, amounts))
    return result


def _owed_days(ctx: Context, staff: Staff, month: date) -> int:
    """Unpaid days that changes to months already approved add or give back."""
    query = select(PayrollMonth).where(
        PayrollMonth.school_id == staff.school_id,
        PayrollMonth.month < month,
        PayrollMonth.status != "draft",
    )
    approved = {r.month: r.approved_at for r in ctx.db.scalars(query)}
    if not approved:
        return 0
    latest = max(t for t in approved.values() if t)
    changes = select(StaffDayChange).where(
        StaffDayChange.staff_id == staff.id,
        StaffDayChange.approved.is_(True),
        StaffDayChange.on < month,
    )
    cost = {"absent": 100, "half": 50}
    total = 0
    for change in ctx.db.scalars(changes):
        counted = approved.get(change.on.replace(day=1))
        # Decided after its month was paid out, and not yet taken into a later month.
        if counted and change.updated_at > counted and change.updated_at > latest:
            total += cost.get(change.new, 0) - cost.get(change.old or "", 0)
    return total


def _insured_before(ctx: Context, staff_id: UUID, month: date) -> bool:
    """Whether insurance was taken earlier in the same half year (April or October onwards)."""
    start = date(month.year, 4 if 4 <= month.month <= 9 else 10, 1)
    if month.month < 4:
        start = date(month.year - 1, 10, 1)
    query = (
        select(Slip.lines)
        .join(PayrollMonth, PayrollMonth.id == Slip.month_id)
        .where(Slip.staff_id == staff_id, PayrollMonth.month >= start, PayrollMonth.month < month)
    )
    return any(
        line["name"].startswith("@insurance") for lines in ctx.db.scalars(query) for line in lines
    )


def _advances(ctx: Context, staff_id: UUID) -> list[tuple[str, int, int]]:
    """Open advances, oldest first: reference, still owed and the usual part for a month."""
    taken = setup.recovered(ctx, staff_id)
    result = []
    for row in setup.advances_of(ctx, staff_id):
        owed = row.amount - taken.get(str(row.id), 0)
        if not row.closed and owed > 0:
            result.append((str(row.id), owed, min(row.monthly, owed)))
    return result


def _lines(result: Result, advances: list[tuple[str, int, int]]) -> list[dict[str, Any]]:
    """The lines to keep. What was taken for advances is split by advance."""
    kept: list[dict[str, Any]] = []
    for line in result.lines:
        base = {"name": line.name, "kind": line.kind, "amount": line.amount, "basis": line.basis}
        if line.name != "@advance":
            kept.append(base)
            continue
        left = line.amount
        for ref, owed, _ in advances:
            part = min(left, owed)
            if part:
                kept.append({**base, "amount": part, "ref": ref})
                left -= part
    return kept


def _make(
    ctx: Context, month: PayrollMonth, staff: Staff, parts: dict[str, Any], rates: Rates
) -> Slip | None:
    """One slip, or nothing for someone without a salary. Raises `TooLittle`."""
    periods = _periods(ctx, staff, month.month, parts)
    if not periods:
        return None
    first, last = month.month, _last(month.month)
    typed = ctx.db.get(MonthInput, (month.id, staff.id))
    advances = _advances(ctx, staff.id)
    wanted = sum(usual for _, _, usual in advances)
    if typed and typed.advance_amount is not None:
        wanted = min(typed.advance_amount, sum(owed for _, owed, _ in advances))
    result = calculate(
        month_days=last.day,
        divisor={"month": last.day, "thirty": 30, "twenty_six": 26}[
            reach.settings(ctx, month.school_id).day_basis
        ],
        periods=periods,
        unpaid=attendance.line(ctx, staff, first, last).unpaid + _owed_days(ctx, staff, first),
        rates=rates,
        insured_before=_insured_before(ctx, staff.id, first),
        income_tax=typed.income_tax if typed else 0,
        adjustment=typed.adjustment if typed else 0,
        adjustment_reason=typed.adjustment_reason if typed else None,
        advance=wanted,
    )
    return Slip(
        id=uuid7(),
        organization_id=ctx.organization.id,
        month_id=month.id,
        staff_id=staff.id,
        days_paid=result.days_paid,
        days_unpaid=result.days_unpaid,
        lines=_lines(result, advances),
        gross=result.gross,
        deductions=result.deductions,
        net=result.net,
        employer=result.employer,
    )


def _rates(ctx: Context, school_id: UUID, month: date) -> Rates:
    rows = setup.rate_sets(ctx, school_id)
    found = [setup.in_force(rows, kind, month) for kind in KINDS]
    fund, insurance, tax = found
    if fund is None or insurance is None or tax is None:
        raise conflict("rates_missing")
    return Rates(fund, insurance, tax)


def _parts(ctx: Context, school_id: UUID) -> dict[str, Any]:
    return {str(p.id): p for p in setup.parts_of(ctx, school_id)}


def prepare(ctx: Context, school_id: UUID, body: s.Prepare) -> s.PayMonthDetail:
    setup.change(ctx, school_id)
    month, _ = attendance.month_range(body.month)
    if month > today(ctx):
        raise invalid("month", "invalid")
    query = select(PayrollMonth).where(
        PayrollMonth.school_id == school_id, PayrollMonth.month == month
    )
    row = ctx.db.scalars(query.with_for_update()).one_or_none()
    if row and row.status != "draft":
        raise conflict("month_locked")
    earlier = select(PayrollMonth.id).where(
        PayrollMonth.school_id == school_id,
        PayrollMonth.month < month,
        PayrollMonth.status == "draft",
    )
    if ctx.db.scalars(earlier).first():
        raise conflict("earlier_draft")
    people = _employed(ctx, school_id, month)
    closed = attendance.closed_campuses(ctx, school_id, month)
    if {p.campus_id for p in people} - closed:
        raise conflict("attendance_open")
    rates = _rates(ctx, school_id, month)
    if row is None:
        row = PayrollMonth(
            id=uuid7(),
            organization_id=ctx.organization.id,
            school_id=school_id,
            month=month,
            status="draft",
            prepared_by=ctx.user.id,
            version=1,
        )
        ctx.db.add(row)
    else:
        row.prepared_by = ctx.user.id
        row.version += 1
        ctx.db.execute(delete(Slip).where(Slip.month_id == row.id))
    ctx.db.flush()
    parts = _parts(ctx, school_id)
    skipped, made = [], 0
    for staff in people:
        try:
            slip = _make(ctx, row, staff, parts, rates)
        except TooLittle:
            slip = None
        if slip is None:
            skipped.append(staff.full_name)
        else:
            ctx.db.add(slip)
            made += 1
    ctx.db.flush()
    _event(ctx, "hr_payroll.prepared", row, people=made)
    return _detail(ctx, row, skipped)


def save_input(ctx: Context, month_id: UUID, staff_id: UUID, body: s.InputSave) -> s.Slip:
    school_id = _found(ctx, month_id).school_id
    setup.change(ctx, school_id)
    month = _found(ctx, month_id)
    if month.status != "draft":
        raise conflict("month_locked")
    staff = setup.person(ctx, staff_id)
    if staff.school_id != month.school_id:
        raise not_found()
    setup.not_own(ctx, staff)
    typed = ctx.db.get(MonthInput, (month_id, staff_id)) or MonthInput(
        month_id=month_id,
        staff_id=staff_id,
        organization_id=ctx.organization.id,
        income_tax=0,
        adjustment=0,
    )
    sent = body.model_dump(exclude_unset=True)
    for key, value in sent.items():
        if key in ("income_tax", "adjustment"):
            value = value or 0
        setattr(typed, key, value)
    if typed.adjustment and not typed.adjustment_reason:
        raise invalid("adjustment_reason", "required")
    ctx.db.add(typed)
    ctx.db.flush()
    ctx.db.execute(delete(Slip).where(Slip.month_id == month_id, Slip.staff_id == staff_id))
    try:
        slip = _make(ctx, month, staff, _parts(ctx, school_id), _rates(ctx, school_id, month.month))
    except TooLittle:
        raise conflict("pay_too_little") from None
    if slip is None:
        raise not_found()
    ctx.db.add(slip)
    month.version += 1
    ctx.db.flush()
    _event(
        ctx, "hr_payroll.input_changed", month,
        number=staff.employee_number, fields=", ".join(sorted(sent)),
    )  # fmt: skip
    return _slip(slip, staff, month.month)


# Approving and paying


def approve(ctx: Context, month_id: UUID, body: s.VersionOnly) -> s.PayMonth:
    school_id = _found(ctx, month_id, setup.APPROVE).school_id
    setup.change(ctx, school_id, setup.APPROVE)
    row = _found(ctx, month_id, setup.APPROVE)
    ctx.require_confirmation()
    check_version(row, body.version)
    if row.status != "draft":
        raise conflict("already_decided")
    slips = _slips(ctx, month_id)
    if row.prepared_by == ctx.user.id or any(p.user_id == ctx.user.id for _, p in slips):
        raise conflict("own_request")
    if not slips:
        raise conflict("status_conflict")
    row.status, row.approved_by, row.approved_at = "approved", ctx.user.id, clock.now()
    ctx.db.flush()
    _event(ctx, "hr_payroll.approved", row, people=len(slips))
    return _month(ctx, row, _who(ctx, [row]))


def paid(ctx: Context, month_id: UUID, body: s.Paid) -> s.PayMonth:
    school_id = _found(ctx, month_id).school_id
    setup.change(ctx, school_id)
    row = _found(ctx, month_id)
    check_version(row, body.version)
    if row.status != "approved":
        raise conflict("status_conflict")
    if body.paid_on > today(ctx) or body.paid_on < row.month:
        raise invalid("paid_on", "invalid")
    row.status, row.paid_on = "paid", body.paid_on
    row.method, row.reference = body.method, body.reference or None
    ctx.db.flush()
    _event(ctx, "hr_payroll.paid", row, paid_on=body.paid_on.isoformat(), method=body.method)
    return _month(ctx, row, _who(ctx, [row]))


def bank_file(ctx: Context, month_id: UUID) -> tuple[bytes, str]:
    row = _found(ctx, month_id)
    ctx.require_confirmation()
    if row.status == "draft":
        raise conflict("status_conflict")
    slips = _slips(ctx, month_id)
    numbers = {
        n.staff_id: n
        for n in ctx.db.scalars(
            select(StaffPrivate).where(StaffPrivate.staff_id.in_([p.id for _, p in slips]))
        )
    }
    lines = []
    for slip, staff in slips:
        kept = numbers.get(staff.id)
        lines.append(
            [
                staff.employee_number,
                staff.full_name,
                setup.open_number(kept.bank_account) if kept else None,
                setup.open_number(kept.bank_code) if kept else None,
                slip.net / 100,
            ]
        )
    headings = ["Employee number", "Name", "Bank account", "Bank code", "Net pay"]
    data = spreadsheet.write("Salaries", headings, lines)
    _event(ctx, "hr_payroll.downloaded", row, rows=len(lines))
    return data, f"salaries-{row.month:%Y-%m}.xlsx"


# A person's own slips


def signed(amount: int) -> str:
    return money(amount) if amount >= 0 else f"-{money(-amount)}"


def _own_slips(ctx: Context) -> tuple[Staff, list[tuple[Slip, PayrollMonth]]]:
    staff = reach.own(ctx)
    query = (
        select(Slip, PayrollMonth)
        .join(PayrollMonth, PayrollMonth.id == Slip.month_id)
        .where(Slip.staff_id == staff.id, PayrollMonth.status != "draft")
        .order_by(PayrollMonth.month.desc())
    )
    return staff, list(ctx.db.execute(query).tuples())


def my_slips(ctx: Context) -> s.SlipList:
    _, rows = _own_slips(ctx)
    return s.SlipList(
        items=[
            s.SlipSummary(id=slip.id, month=f"{month.month:%Y-%m}", net=slip.net)
            for slip, month in rows
        ]
    )


def _own(ctx: Context, slip_id: UUID) -> tuple[Staff, Slip, PayrollMonth]:
    staff, rows = _own_slips(ctx)
    for slip, month in rows:
        if slip.id == slip_id:
            return staff, slip, month
    raise not_found()


def my_slip(ctx: Context, slip_id: UUID) -> s.Slip:
    staff, slip, month = _own(ctx, slip_id)
    return _slip(slip, staff, month.month)


def my_slip_file(ctx: Context, slip_id: UUID) -> tuple[bytes, str]:
    staff, slip, month = _own(ctx, slip_id)
    ctx.require_confirmation()
    school = organizations.hierarchy(ctx.db).school_names[staff.school_id]

    def table(title: str, kind: str, total: int | None = None) -> str:
        found = [line for line in slip.lines if line["kind"] == kind]
        if not found:
            return ""
        body = "".join(
            f"<tr><td>{pdf.text(PRINTED.get(x['name'], x['name']))}</td>"
            f"<td>{pdf.text(x['basis'] or '')}</td>"
            f"<td class='end'>{signed(x['amount'])}</td></tr>"
            for x in found
        )
        if total is not None:
            body += f"<tr><th colspan='2'>Total</th><th class='end'>{money(total)}</th></tr>"
        return f"<h2>{title}</h2><table><tbody>{body}</tbody></table>"

    body = (
        f"<div class='head'><h1>{pdf.text(school)}</h1><p>Salary slip {month.month:%B %Y}</p></div>"
        f"<p>{pdf.text(staff.full_name)}, {pdf.text(staff.employee_number)}, "
        f"{pdf.text(staff.designation)}</p>"
        f"<p>Days paid: {slip.days_paid / 100:g}. Days without pay: {slip.days_unpaid / 100:g}.</p>"
        f"{table('Earnings', 'earning', slip.gross)}"
        f"{table('Deductions', 'deduction', slip.deductions)}"
        f"<h2>Net pay: Rs {money(slip.net)}</h2>"
        f"{table('Paid by the school besides', 'employer')}"
    )
    data = pdf.make(f"Salary slip {month.month:%B %Y}", body)
    record(ctx, staff, "hr_slip.downloaded", month=f"{month.month:%Y-%m}")
    return data, f"salary-slip-{month.month:%Y-%m}.pdf"
