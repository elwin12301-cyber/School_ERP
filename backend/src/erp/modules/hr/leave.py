"""Leave types, balances, requests and who decides them.

Days are in hundredths. A balance is the sum of entries that are only added (FR-006). The grant of a
year is written once, when the year has begun and something first happens to it; until then it is
worked out and shown.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import cast
from uuid import UUID, uuid7

from sqlalchemy import func, select

from erp.core import clock, paging
from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.attendance import public as attendance
from erp.modules.audit.public import Event
from erp.modules.hr import reach
from erp.modules.hr import schemas as s
from erp.modules.hr.models import LeaveEntry, LeaveType, Staff, StaffLeave, StaffSettings
from erp.modules.hr.records import record, today
from erp.modules.hr.settings import check_version

OPEN = ("waiting", "approved")
LONGEST = timedelta(days=366)


# Days


def leave_year(start_month: int, on: date) -> int:
    """A leave year is named after the calendar year it begins in."""
    return on.year if on.month >= start_month else on.year - 1


@dataclass
class Memo:
    """What many people of one school share, read once for a screen that lists them all."""

    settings: StaffSettings | None = None
    calendars: dict[tuple[UUID, date, date], tuple[set[date], set[date]]] = field(
        default_factory=dict
    )


def offs(ctx: Context, staff: Staff, memo: Memo | None = None) -> set[int]:
    """The weekly days off of a person, Monday being 1."""
    if staff.weekly_offs is not None:
        return set(staff.weekly_offs)
    settings = (memo and memo.settings) or reach.settings(ctx, staff.school_id)
    if memo:
        memo.settings = settings
    return set(settings.teaching_offs if staff.teaching else settings.other_offs)


def working_days(
    ctx: Context, staff: Staff, first: date, last: date, memo: Memo | None = None
) -> list[date]:
    """The days on which this person is expected at work."""
    memo = memo or Memo()
    key = (staff.campus_id, first, last)
    if key not in memo.calendars:
        memo.calendars[key] = attendance.staff_calendar(
            ctx, staff.school_id, staff.campus_id, first, last
        )
    holidays, extra = memo.calendars[key]
    weekly = offs(ctx, staff, memo)
    every = (first + timedelta(days=i) for i in range((last - first).days + 1))
    return [d for d in every if d in extra or (d not in holidays and d.isoweekday() not in weekly)]


def _amounts(days: list[date], half: bool, start_month: int) -> dict[int, int]:
    """How much of a request falls in each leave year."""
    result: dict[int, int] = {}
    for day in days:
        year = leave_year(start_month, day)
        result[year] = result.get(year, 0) + (50 if half else 100)
    return result


# Balances


def _entries(ctx: Context, staff_id: UUID, type_id: UUID, year: int) -> dict[str, int]:
    query = (
        select(LeaveEntry.kind, func.sum(LeaveEntry.days))
        .where(
            LeaveEntry.staff_id == staff_id,
            LeaveEntry.type_id == type_id,
            LeaveEntry.leave_year == year,
        )
        .group_by(LeaveEntry.kind)
    )
    return {kind: int(total) for kind, total in ctx.db.execute(query).tuples()}


def _first_year(start_month: int, staff: Staff, kind: LeaveType) -> int:
    return max(
        leave_year(start_month, staff.joined_on), leave_year(start_month, kind.created_at.date())
    )


def _grant(start_month: int, staff: Staff, kind: LeaveType, year: int) -> int:
    """The days of a year, less for someone who joined during it, to the nearest half day."""
    full = kind.days_per_year * 100
    if leave_year(start_month, staff.joined_on) != year:
        return 0 if staff.joined_on > date(year + 1, start_month, 1) else full
    months = 12 - (staff.joined_on.month - start_month) % 12
    return (full * months + 300) // 600 * 50


def _sums(ctx: Context, staff: Staff, kind: LeaveType, year: int) -> dict[str, int]:
    start = reach.settings(ctx, staff.school_id).leave_year_month
    found = _entries(ctx, staff.id, kind.id, year)
    if "grant" not in found:
        found["grant"] = _grant(start, staff, kind, year)
        found["carried"] = 0
        if year > _first_year(start, staff, kind):
            left = sum(_sums(ctx, staff, kind, year - 1).values())
            found["carried"] = min(max(left, 0), kind.carry_over * 100)
    return found


def balance(ctx: Context, staff: Staff, kind: LeaveType, year: int) -> s.Balance:
    found = _sums(ctx, staff, kind, year)
    return s.Balance(
        type_id=kind.id,
        name=kind.name,
        leave_year=year,
        granted=sum(found.get(k, 0) for k in ("grant", "carried", "adjusted")),
        taken=-(found.get("taken", 0) + found.get("returned", 0)),
        remaining=sum(found.values()),
    )


def _add_entry(ctx: Context, staff: Staff, kind: LeaveType, year: int, what: str, days: int,
               request_id: UUID | None = None, reason: str | None = None) -> None:  # fmt: skip
    ctx.db.add(
        LeaveEntry(
            id=uuid7(),
            organization_id=ctx.organization.id,
            staff_id=staff.id,
            type_id=kind.id,
            leave_year=year,
            days=days,
            kind=what,
            request_id=request_id,
            reason=reason,
            by=ctx.user.id,
        )
    )
    ctx.db.flush()


def _write_grant(ctx: Context, staff: Staff, kind: LeaveType, year: int) -> None:
    """Keep the grant of a year that has begun, so a later change of the type leaves it alone."""
    start = reach.settings(ctx, staff.school_id).leave_year_month
    if year > leave_year(start, today(ctx)) or "grant" in _entries(ctx, staff.id, kind.id, year):
        return
    found = _sums(ctx, staff, kind, year)
    _add_entry(ctx, staff, kind, year, "grant", found["grant"])
    _add_entry(ctx, staff, kind, year, "carried", found["carried"])


def _types(ctx: Context, school_id: UUID) -> list[LeaveType]:
    query = select(LeaveType).where(LeaveType.school_id == school_id).order_by(LeaveType.name)
    return list(ctx.db.scalars(query))


def _type(ctx: Context, staff: Staff, type_id: UUID) -> LeaveType:
    kind = ctx.db.get(LeaveType, type_id)
    if kind is None or kind.school_id != staff.school_id:
        raise invalid("type_id", "unknown")
    return kind


def balances(ctx: Context, staff: Staff) -> s.Balances:
    start = reach.settings(ctx, staff.school_id).leave_year_month
    year = leave_year(start, today(ctx))
    return s.Balances(
        items=[
            balance(ctx, staff, kind, year) for kind in _types(ctx, staff.school_id) if kind.active
        ]
    )


def view_balances(ctx: Context, staff_id: UUID) -> s.Balances:
    return balances(ctx, reach.person(ctx, staff_id, "hr.leave"))


def my_balances(ctx: Context) -> s.Balances:
    return balances(ctx, reach.own(ctx))


def adjust(ctx: Context, staff_id: UUID, body: s.BalanceAdjust) -> s.Balances:
    staff = reach.person(ctx, staff_id, "hr.leave")
    reach.require_active_school(ctx, staff.school_id)
    reach.lock(ctx, staff.school_id)
    staff = reach.person(ctx, staff_id, "hr.leave")
    if staff.user_id == ctx.user.id:
        raise conflict("own_request")
    kind = _type(ctx, staff, body.type_id)
    start = reach.settings(ctx, staff.school_id).leave_year_month
    year = leave_year(start, today(ctx))
    _write_grant(ctx, staff, kind, year)
    _add_entry(ctx, staff, kind, year, "adjusted", body.days, reason=body.reason)
    record(ctx, staff, "hr_balance.adjusted", days=body.days / 100, reason=body.reason)
    return balances(ctx, staff)


# Leave types


def types(ctx: Context, school_id: UUID) -> s.LeaveTypes:
    reach.view(ctx, school_id)
    return s.LeaveTypes(items=[s.LeaveType.model_validate(t) for t in _types(ctx, school_id)])


def save_type(ctx: Context, school_id: UUID, body: s.LeaveTypeSave) -> object:
    reach.view(ctx, school_id, "hr.setup")
    reach.change_school(ctx, school_id, "hr.setup")
    values = body.model_dump(exclude={"id", "version"})
    if body.id:
        row = ctx.db.get(LeaveType, body.id, with_for_update=True)
        if row is None or row.school_id != school_id:
            raise not_found()
        check_version(row, body.version)
        for key, value in values.items():
            setattr(row, key, value)
    else:
        row = LeaveType(
            id=uuid7(),
            organization_id=ctx.organization.id,
            school_id=school_id,
            version=1,
            **values,
        )
        ctx.db.add(row)
    ctx.db.flush()
    ctx.record(
        Event(
            "hr_leave_type.saved", "success", "leave_type", row.id, school_id,
            new={k: v for k, v in values.items() if k != "half_days"},
        )
    )  # fmt: skip
    return row


# Requests


def _split(ctx: Context, staff: Staff, kind: LeaveType, days: list[date], half: bool) -> int:
    """How many of these days would be without pay if the request were approved now."""
    start = reach.settings(ctx, staff.school_id).leave_year_month
    unpaid = 0
    for year, amount in _amounts(days, half, start).items():
        left = max(balance(ctx, staff, kind, year).remaining, 0) if kind.paid else 0
        unpaid += max(amount - left, 0)
    return unpaid


def _out(ctx: Context, rows: Iterable[tuple[StaffLeave, Staff]]) -> list[s.Leave]:
    rows = list(rows)
    names = {
        t.id: t
        for t in ctx.db.scalars(
            select(LeaveType).where(LeaveType.id.in_([r.type_id for r, _ in rows]))
        )
    }
    result = []
    for row, staff in rows:
        unpaid = row.unpaid_days
        if row.status == "waiting":  # the approver is told before approving
            days = working_days(ctx, staff, row.first_day, row.last_day)
            unpaid = _split(ctx, staff, names[row.type_id], days, row.half)
        taught: list[str] = []
        if staff.user_id and row.status in OPEN:
            found = academics.classes_taught(ctx, [staff.user_id], row.first_day)
            taught = found.get(staff.user_id, [])
        result.append(
            s.Leave(
                id=row.id,
                staff_id=staff.id,
                full_name=staff.full_name,
                type_id=row.type_id,
                type_name=names[row.type_id].name,
                first_day=row.first_day,
                last_day=row.last_day,
                half=row.half,
                days=row.days,
                unpaid_days=unpaid,
                reason=row.reason,
                status=cast(s.LeaveStatus, row.status),
                note=row.note,
                classes=taught,
                version=row.version,
            )
        )
    return result


def _page(ctx: Context, cursor: str | None, *where: object) -> s.LeavePage:
    query = select(StaffLeave).join(Staff, Staff.id == StaffLeave.staff_id).where(*where)  # type: ignore[arg-type]
    rows, next_cursor = paging.page(ctx.db, query, StaffLeave.id, cursor, 50)
    ids = [r.staff_id for r in rows]
    people = {p.id: p for p in ctx.db.scalars(select(Staff).where(Staff.id.in_(ids)))}
    return s.LeavePage(
        items=_out(ctx, ((r, people[r.staff_id]) for r in rows)), next_cursor=next_cursor
    )


def listing(
    ctx: Context, school_id: UUID, status: str | None, on: date | None, cursor: str | None
) -> s.LeavePage:
    reach.view(ctx, school_id)
    where = [
        Staff.school_id == school_id,
        Staff.campus_id.in_(reach.campuses(ctx, school_id, "hr.view")),
    ]
    if on:  # who is away
        status = status or "approved"
        where += [StaffLeave.first_day <= on, StaffLeave.last_day >= on]
    if status:
        where.append(StaffLeave.status == status)
    return _page(ctx, cursor, *where)


def mine(ctx: Context, cursor: str | None) -> s.LeavePage:
    staff = reach.own(ctx)
    return _page(ctx, cursor, StaffLeave.staff_id == staff.id)


def _wanted(ctx: Context, staff: Staff, body: s.LeaveAsk) -> tuple[LeaveType, list[date]]:
    kind = _type(ctx, staff, body.type_id)
    if not kind.active:
        raise invalid("type_id", "unknown")
    if body.first_day < staff.joined_on:
        raise invalid("first_day", "invalid")
    if body.last_day < body.first_day or body.last_day - body.first_day > LONGEST:
        raise invalid("last_day", "invalid")
    if staff.left_on and body.last_day > staff.left_on:
        raise invalid("last_day", "invalid")
    if body.half and (not kind.half_days or body.first_day != body.last_day):
        raise invalid("half", "invalid")
    days = working_days(ctx, staff, body.first_day, body.last_day)
    if not days:
        raise invalid("first_day", "no_working_day")
    return kind, days


def count(ctx: Context, body: s.LeaveAsk) -> s.LeaveCount:
    """What a request would take, shown before it is sent."""
    staff = reach.own(ctx)
    kind, days = _wanted(ctx, staff, body)
    start = reach.settings(ctx, staff.school_id).leave_year_month
    year = leave_year(start, body.first_day)
    return s.LeaveCount(
        days=sum(_amounts(days, body.half, start).values()),
        unpaid_days=_split(ctx, staff, kind, days, body.half),
        remaining=balance(ctx, staff, kind, year).remaining,
    )


def ask(ctx: Context, body: s.LeaveAsk) -> s.Leave:
    staff = reach.own(ctx)
    reach.require_active_school(ctx, staff.school_id)
    reach.lock(ctx, staff.school_id)
    staff = reach.own(ctx)
    kind, days = _wanted(ctx, staff, body)
    overlap = select(StaffLeave.id).where(
        StaffLeave.staff_id == staff.id,
        StaffLeave.status.in_(OPEN),
        StaffLeave.first_day <= body.last_day,
        StaffLeave.last_day >= body.first_day,
    )
    if ctx.db.scalars(overlap).first():
        raise conflict("leave_overlaps")
    row = StaffLeave(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=staff.school_id,
        staff_id=staff.id,
        type_id=kind.id,
        first_day=body.first_day,
        last_day=body.last_day,
        half=body.half,
        days=len(days) * (50 if body.half else 100),
        reason=body.reason or None,
        asked_by=ctx.user.id,
        status="waiting",
        unpaid_days=0,
        version=1,
    )
    ctx.db.add(row)
    ctx.db.flush()
    _log(ctx, staff, row, "hr_leave.asked")
    return _out(ctx, [(row, staff)])[0]


def _log(ctx: Context, staff: Staff, row: StaffLeave, action: str) -> None:
    record(
        ctx, staff, action,
        first_day=row.first_day.isoformat(), last_day=row.last_day.isoformat(), status=row.status,
    )  # fmt: skip


def _approve(ctx: Context, staff: Staff, row: StaffLeave) -> None:
    kind = _type(ctx, staff, row.type_id)
    days = working_days(ctx, staff, row.first_day, row.last_day)
    start = reach.settings(ctx, staff.school_id).leave_year_month
    row.days = len(days) * (50 if row.half else 100)
    unpaid = 0
    for year, amount in _amounts(days, row.half, start).items():
        paid = 0
        if kind.paid:
            _write_grant(ctx, staff, kind, year)
            paid = min(amount, max(balance(ctx, staff, kind, year).remaining, 0))
        if paid:
            _add_entry(ctx, staff, kind, year, "taken", -paid, row.id)
        unpaid += amount - paid
    row.unpaid_days = unpaid


def _give_back(ctx: Context, staff: Staff, row: StaffLeave) -> None:
    kind = _type(ctx, staff, row.type_id)
    query = select(LeaveEntry).where(LeaveEntry.request_id == row.id, LeaveEntry.kind == "taken")
    for entry in ctx.db.scalars(query).all():
        _add_entry(ctx, staff, kind, entry.leave_year, "returned", -entry.days, row.id)


def _locked(ctx: Context, leave_id: UUID) -> StaffLeave:
    row = ctx.db.get(StaffLeave, leave_id, with_for_update=True)
    if row is None:
        raise not_found()
    return row


def decide(ctx: Context, leave_id: UUID, body: s.LeaveDecide) -> s.Leave:
    school_id = _locked(ctx, leave_id).school_id
    reach.lock(ctx, school_id)
    row = _locked(ctx, leave_id)
    staff = reach.person(ctx, row.staff_id, "hr.leave")
    reach.require_active_school(ctx, staff.school_id)
    if staff.user_id == ctx.user.id or row.asked_by == ctx.user.id:
        raise conflict("own_request")
    check_version(row, body.version)
    wanted = "approved" if body.decision == "cancel" else "waiting"
    if row.status != wanted:
        raise conflict("already_decided")
    if body.decision == "refuse" and not body.note:
        raise invalid("note", "required")
    if body.decision == "approve":
        _approve(ctx, staff, row)
        row.status = "approved"
    elif body.decision == "refuse":
        row.status = "refused"
    else:
        _give_back(ctx, staff, row)
        row.status = "cancelled"
    row.decided_by, row.decided_at, row.note = ctx.user.id, clock.now(), body.note or None
    ctx.db.flush()
    _log(ctx, staff, row, "hr_leave.decided")
    return _out(ctx, [(row, staff)])[0]


def withdraw(ctx: Context, leave_id: UUID, body: s.VersionOnly) -> s.Leave:
    """Their own request: while it waits, or approved leave that has not begun."""
    staff = reach.own(ctx)
    reach.lock(ctx, staff.school_id)
    staff = reach.own(ctx)
    row = _locked(ctx, leave_id)
    if row.staff_id != staff.id:
        raise not_found()
    check_version(row, body.version)
    if row.status == "approved" and row.first_day > today(ctx):
        _give_back(ctx, staff, row)
    elif row.status != "waiting":
        raise conflict("already_decided")
    row.status = "withdrawn"
    ctx.db.flush()
    _log(ctx, staff, row, "hr_leave.decided")
    return _out(ctx, [(row, staff)])[0]


def approved_leave(
    ctx: Context, staff_ids: list[UUID], first: date, last: date
) -> dict[UUID, list[StaffLeave]]:
    query = select(StaffLeave).where(
        StaffLeave.staff_id.in_(staff_ids),
        StaffLeave.status == "approved",
        StaffLeave.first_day <= last,
        StaffLeave.last_day >= first,
    )
    found: dict[UUID, list[StaffLeave]] = {}
    for row in ctx.db.scalars(query):
        found.setdefault(row.staff_id, []).append(row)
    return found


def days_of_leave(
    ctx: Context,
    staff: Staff,
    first: date,
    last: date,
    rows: list[StaffLeave] | None = None,
    memo: Memo | None = None,
) -> dict[date, tuple[int, int]]:
    """For each day of approved leave: how much is leave, and how much of that is without pay.

    The paid days of a request are the earlier ones.
    """
    if rows is None:
        rows = approved_leave(ctx, [staff.id], first, last).get(staff.id, [])
    result: dict[date, tuple[int, int]] = {}
    for row in rows:
        each, unpaid = 50 if row.half else 100, row.unpaid_days
        for day in reversed(working_days(ctx, staff, row.first_day, row.last_day, memo)):
            part = min(each, unpaid)
            unpaid -= part
            if first <= day <= last:
                result[day] = (each, part)
    return result
