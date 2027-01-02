"""What payroll needs before a month: parts, rates, salaries, numbers and advances."""

from datetime import date, timedelta
from typing import Any, cast
from uuid import UUID, uuid7

from sqlalchemy import or_, select

from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.access import public as access
from erp.modules.audit.public import Event
from erp.modules.hr import reach
from erp.modules.hr import schemas as s
from erp.modules.hr.models import (
    Advance,
    PayrollMonth,
    RateSet,
    Salary,
    SalaryPart,
    Slip,
    Staff,
    StaffPrivate,
)
from erp.modules.hr.records import record, today
from erp.modules.hr.settings import check_version
from erp.modules.identity import public as identity

PREPARE, APPROVE = "payroll.prepare", "payroll.approve"
NUMBERS = ("pan", "bank_account", "bank_code", "fund_number", "insurance_number")


def school(ctx: Context, school_id: UUID, *codes: str) -> None:
    """Payroll is seen and done at the level of the school."""
    held = [c for c in codes or (PREPARE,) if ctx.grants.allows(c, access.school(school_id))]
    if not held:
        raise not_found()
    reach.enabled(ctx, school_id)


def change(ctx: Context, school_id: UUID, code: str = PREPARE) -> None:
    school(ctx, school_id, code)
    reach.require_active_school(ctx, school_id)
    reach.lock(ctx, school_id)


def person(ctx: Context, staff_id: UUID) -> Staff:
    row = ctx.db.get(Staff, staff_id)
    if row is None:
        raise not_found()
    school(ctx, row.school_id)
    return row


def not_own(ctx: Context, staff: Staff) -> None:
    if staff.user_id == ctx.user.id:
        raise conflict("own_request")


def names(ctx: Context, ids: set[UUID]) -> dict[UUID, str]:
    return {i: u.full_name for i, u in identity.get_users(ctx.db, ids).items()}


# The people to pay


def staff(ctx: Context, school_id: UUID) -> s.PayStaff:
    """Those who work or worked here, with only what payroll needs to pick them."""
    school(ctx, school_id)
    query = select(Staff).where(
        Staff.school_id == school_id,
        or_(Staff.left_on.is_(None), Staff.left_on >= today(ctx) - timedelta(days=62)),
    )
    paid = set(ctx.db.scalars(select(Salary.staff_id)))
    return s.PayStaff(
        items=[
            s.PayPerson(
                staff_id=p.id,
                full_name=p.full_name,
                employee_number=p.employee_number,
                designation=p.designation,
                has_salary=p.id in paid,
            )
            for p in ctx.db.scalars(query.order_by(Staff.search_name, Staff.id))
        ]
    )


# Parts of a salary


def parts_of(ctx: Context, school_id: UUID) -> list[SalaryPart]:
    query = select(SalaryPart).where(SalaryPart.school_id == school_id)
    return list(ctx.db.scalars(query.order_by(SalaryPart.kind.desc(), SalaryPart.name)))


def parts(ctx: Context, school_id: UUID) -> s.Parts:
    school(ctx, school_id)
    return s.Parts(items=[s.Part.model_validate(p) for p in parts_of(ctx, school_id)])


def save_part(ctx: Context, school_id: UUID, body: s.PartSave) -> object:
    change(ctx, school_id)
    values = body.model_dump(exclude={"id", "version"})
    if body.id:
        row = ctx.db.get(SalaryPart, body.id, with_for_update=True)
        if row is None or row.school_id != school_id:
            raise not_found()
        check_version(row, body.version)
        for key, value in values.items():
            setattr(row, key, value)
    else:
        row = SalaryPart(
            id=uuid7(),
            organization_id=ctx.organization.id,
            school_id=school_id,
            version=1,
            **values,
        )
        ctx.db.add(row)
    ctx.db.flush()
    ctx.record(
        Event("hr_salary_part.saved", "success", "salary_part", row.id, school_id, new=values)
    )
    return row


# Rates


def rate_sets(ctx: Context, school_id: UUID) -> list[RateSet]:
    query = select(RateSet).where(RateSet.school_id == school_id)
    return list(ctx.db.scalars(query.order_by(RateSet.from_day.desc(), RateSet.id.desc())))


def _rate(row: RateSet, who: dict[UUID, str]) -> s.RateSet:
    return s.RateSet(
        id=row.id,
        kind=cast(s.RateKind, row.kind),
        from_day=row.from_day,
        values=s.RateValues(**row.data),
        confirmed_by=who.get(row.confirmed_by, ""),
        at=row.at,
    )


def rates(ctx: Context, school_id: UUID) -> s.RateSets:
    school(ctx, school_id, PREPARE, APPROVE)
    rows = rate_sets(ctx, school_id)
    who = names(ctx, {r.confirmed_by for r in rows})
    return s.RateSets(items=[_rate(r, who) for r in rows])


def add_rates(ctx: Context, school_id: UUID, body: s.RateSave) -> s.RateSet:
    change(ctx, school_id)
    if body.from_day.day != 1:
        raise invalid("from_day", "invalid")
    values = body.values
    if body.kind == "professional_tax":
        if values.slabs is None:
            raise invalid("values", "required")
    elif values.employee_rate is None or values.employer_rate is None:
        raise invalid("values", "required")
    row = RateSet(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=school_id,
        kind=body.kind,
        from_day=body.from_day,
        data=values.model_dump(exclude_none=True),
        confirmed_by=ctx.user.id,
    )
    ctx.db.add(row)
    ctx.db.flush()
    ctx.db.refresh(row)
    ctx.record(
        Event(
            "hr_rates.confirmed", "success", "school", school_id, school_id,
            new={"kind": body.kind, "from_day": body.from_day.isoformat()},
        )
    )  # fmt: skip
    return _rate(row, names(ctx, {ctx.user.id}))


# Salaries


def salaries_of(ctx: Context, staff_id: UUID) -> list[Salary]:
    """Oldest first: where two begin on one day, the later entry is the one in force."""
    query = select(Salary).where(Salary.staff_id == staff_id)
    return list(ctx.db.scalars(query.order_by(Salary.from_day, Salary.id)))


def _salary(row: Salary, who: dict[UUID, str]) -> s.Salary:
    return s.Salary(
        from_day=row.from_day,
        lines=[s.Amount(**line) for line in row.lines],
        by=who.get(row.by, ""),
        at=row.at,
    )


def salaries(ctx: Context, staff_id: UUID) -> s.Salaries:
    person(ctx, staff_id)
    rows = salaries_of(ctx, staff_id)
    who = names(ctx, {r.by for r in rows})
    return s.Salaries(items=[_salary(r, who) for r in reversed(rows)])


def set_salary(ctx: Context, staff_id: UUID, body: s.SalarySave) -> s.Salary:
    staff = person(ctx, staff_id)
    change(ctx, staff.school_id)
    staff = person(ctx, staff_id)
    not_own(ctx, staff)
    if body.from_day < staff.joined_on:
        raise invalid("from_day", "invalid")
    known = {p.id for p in parts_of(ctx, staff.school_id) if p.active}
    chosen = [line.part_id for line in body.lines]
    if len(set(chosen)) != len(chosen) or not set(chosen) <= known:
        raise invalid("lines", "unknown")
    approved = select(PayrollMonth.month).where(
        PayrollMonth.school_id == staff.school_id, PayrollMonth.status != "draft"
    )
    last = max(ctx.db.scalars(approved), default=None)
    if last and body.from_day.replace(day=1) <= last:
        raise conflict("month_locked")
    row = Salary(
        id=uuid7(),
        organization_id=ctx.organization.id,
        staff_id=staff_id,
        from_day=body.from_day,
        lines=[{"part_id": str(x.part_id), "amount": x.amount} for x in body.lines],
        by=ctx.user.id,
    )
    ctx.db.add(row)
    ctx.db.flush()
    ctx.db.refresh(row)
    record(ctx, staff, "hr_salary.set", from_day=body.from_day.isoformat())
    return _salary(row, names(ctx, {ctx.user.id}))


# Identity and bank numbers, kept encrypted


def open_number(value: bytes | None) -> str | None:
    return identity.cipher().decrypt(value).decode() if value else None


def _private(row: StaffPrivate | None) -> s.Private:
    values: dict[str, Any] = {n: open_number(getattr(row, n)) if row else None for n in NUMBERS}
    return s.Private(version=row.version if row else 0, **values)


def identity_numbers(ctx: Context, staff_id: UUID) -> s.Private:
    staff = person(ctx, staff_id)
    ctx.require_confirmation()
    record(ctx, staff, "hr_identity.viewed")
    return _private(ctx.db.get(StaffPrivate, staff_id))


def save_identity(ctx: Context, staff_id: UUID, body: s.PrivateSave) -> s.Private:
    staff = person(ctx, staff_id)
    change(ctx, staff.school_id)
    staff = person(ctx, staff_id)
    not_own(ctx, staff)
    ctx.require_confirmation()
    row = ctx.db.get(StaffPrivate, staff_id)
    if (row.version if row else 0) != body.version:
        raise conflict("changed")
    if row is None:
        row = StaffPrivate(staff_id=staff_id, organization_id=ctx.organization.id, version=0)
        ctx.db.add(row)
    changed = []
    for name, value in body.model_dump(exclude={"version"}, exclude_unset=True).items():
        value = (value or "").strip() or None
        if value != open_number(getattr(row, name)):
            changed.append(name)
            stored = identity.cipher().encrypt(value.encode()) if value else None
            setattr(row, name, stored)
    row.version += 1
    ctx.db.flush()
    if changed:
        record(ctx, staff, "hr_identity.changed", fields=", ".join(changed))
    return _private(row)


# Advances


def recovered(ctx: Context, staff_id: UUID) -> dict[str, int]:
    """How much of each advance approved slips have taken back."""
    query = (
        select(Slip.lines)
        .join(PayrollMonth, PayrollMonth.id == Slip.month_id)
        .where(Slip.staff_id == staff_id, PayrollMonth.status != "draft")
    )
    result: dict[str, int] = {}
    for lines in ctx.db.scalars(query):
        for line in lines:
            if ref := line.get("ref"):
                result[ref] = result.get(ref, 0) + line["amount"]
    return result


def advances_of(ctx: Context, staff_id: UUID) -> list[Advance]:
    query = select(Advance).where(Advance.staff_id == staff_id)
    return list(ctx.db.scalars(query.order_by(Advance.given_on, Advance.id)))


def _advance(row: Advance, taken: dict[str, int]) -> s.Advance:
    return s.Advance(
        id=row.id,
        amount=row.amount,
        monthly=row.monthly,
        given_on=row.given_on,
        reason=row.reason,
        recovered=taken.get(str(row.id), 0),
        closed=row.closed,
        version=row.version,
    )


def advances(ctx: Context, staff_id: UUID) -> s.Advances:
    person(ctx, staff_id)
    taken = recovered(ctx, staff_id)
    return s.Advances(items=[_advance(r, taken) for r in advances_of(ctx, staff_id)])


def add_advance(ctx: Context, staff_id: UUID, body: s.AdvanceSave) -> s.Advance:
    staff = person(ctx, staff_id)
    change(ctx, staff.school_id)
    staff = person(ctx, staff_id)
    not_own(ctx, staff)
    if body.given_on > today(ctx):
        raise invalid("given_on", "invalid")
    row = Advance(
        id=uuid7(),
        organization_id=ctx.organization.id,
        staff_id=staff_id,
        version=1,
        closed=False,
        **body.model_dump(),
    )
    ctx.db.add(row)
    ctx.db.flush()
    record(ctx, staff, "hr_advance.saved", reason=body.reason)
    return _advance(row, {})


def update_advance(ctx: Context, advance_id: UUID, body: s.AdvanceUpdate) -> s.Advance:
    row = ctx.db.get(Advance, advance_id)
    if row is None:
        raise not_found()
    staff = person(ctx, row.staff_id)
    change(ctx, staff.school_id)
    staff = person(ctx, staff.id)
    not_own(ctx, staff)
    row = ctx.db.get(Advance, advance_id, with_for_update=True)
    if row is None:
        raise not_found()
    check_version(row, body.version)
    if body.monthly is not None:
        row.monthly = body.monthly
    if body.closed is not None:
        row.closed = body.closed
    ctx.db.flush()
    record(ctx, staff, "hr_advance.saved", reason=body.reason)
    return _advance(row, recovered(ctx, staff.id))


def in_force(rows: list[RateSet], kind: str, on: date) -> dict[str, Any] | None:
    """The latest confirmed set of a kind that has begun. `rows` are newest first."""
    return next((r.data for r in rows if r.kind == kind and r.from_day <= on), None)
