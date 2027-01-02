"""Who was at work each day, and closing a month for pay (Story 3).

Leave and days off are worked out, never stored. After a month is closed, a day changes only when
a second person approves it (FR-009).
"""

from datetime import date, timedelta
from typing import cast
from uuid import UUID, uuid7

from sqlalchemy import or_, select

from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.audit.public import Event
from erp.modules.hr import leave, reach
from erp.modules.hr import schemas as s
from erp.modules.hr.models import (
    AttendanceMonth,
    Staff,
    StaffDay,
    StaffDayChange,
    StaffLeave,
)
from erp.modules.hr.records import record, today

CODE = "hr.attendance"


def month_range(month: str) -> tuple[date, date]:
    try:
        year, number = (int(p) for p in month.split("-"))
        first = date(year, number, 1)
    except ValueError:
        raise invalid("month", "invalid") from None
    return first, date(year + number // 12, number % 12 + 1, 1) - timedelta(days=1)


def _campuses(ctx: Context, school_id: UUID, campus_id: UUID | None) -> list[UUID]:
    reach.view(ctx, school_id, CODE)
    covered = reach.campuses(ctx, school_id, CODE)
    if campus_id is None:
        return covered
    if campus_id not in covered:
        raise not_found()
    return [campus_id]


def employed(
    ctx: Context, school_id: UUID, campuses: list[UUID], first: date, last: date
) -> list[Staff]:
    query = (
        select(Staff)
        .where(
            Staff.school_id == school_id,
            Staff.campus_id.in_(campuses),
            Staff.joined_on <= last,
            or_(Staff.left_on.is_(None), Staff.left_on >= first),
        )
        .order_by(Staff.search_name, Staff.id)
    )
    return list(ctx.db.scalars(query))


def closed_campuses(ctx: Context, school_id: UUID, month: date) -> set[UUID]:
    query = select(AttendanceMonth.campus_id).where(
        AttendanceMonth.school_id == school_id, AttendanceMonth.month == month.replace(day=1)
    )
    return set(ctx.db.scalars(query))


def _records(ctx: Context, people: list[Staff], first: date, last: date) -> dict:  # type: ignore[type-arg]
    query = select(StaffDay).where(
        StaffDay.staff_id.in_([p.id for p in people]), StaffDay.on.between(first, last)
    )
    return {(r.staff_id, r.on): r for r in ctx.db.scalars(query)}


def day(ctx: Context, school_id: UUID, on: date, campus_id: UUID | None) -> s.DayList:
    campuses = _campuses(ctx, school_id, campus_id)
    people = employed(ctx, school_id, campuses, on, on)
    found = _records(ctx, people, on, on)
    requests = leave.approved_leave(ctx, [p.id for p in people], on, on)
    memo = leave.Memo()
    items = []
    for person in people:
        row = found.get((person.id, on))
        away = leave.days_of_leave(ctx, person, on, on, requests.get(person.id, []), memo).get(on)
        items.append(
            s.DayLine(
                staff_id=person.id,
                full_name=person.full_name,
                designation=person.designation,
                status=cast(s.DayState, row.status) if row else None,
                on_leave=away is not None and away[0] == 100,
                day_off=not leave.working_days(ctx, person, on, on, memo),
                version=row.version if row else 0,
            )
        )
    closed = closed_campuses(ctx, school_id, on)
    return s.DayList(on=on, closed=bool(campuses) and set(campuses) <= closed, items=items)


def save_day(
    ctx: Context, school_id: UUID, on: date, campus_id: UUID | None, body: s.DaySave
) -> s.DayList:
    campuses = _campuses(ctx, school_id, campus_id)
    reach.require_active_school(ctx, school_id)
    reach.lock(ctx, school_id)
    if on > today(ctx):
        raise invalid("on", "invalid")
    people = {p.id: p for p in employed(ctx, school_id, campuses, on, on)}
    found = _records(ctx, list(people.values()), on, on)
    closed = closed_campuses(ctx, school_id, on)
    changes: list[str] = []
    saved = 0
    for entry in body.entries:
        person = people.get(entry.staff_id)
        if person is None:
            raise not_found()
        if person.campus_id in closed:
            raise conflict("month_closed")
        row = found.get((person.id, on))
        if (row.version if row else 0) != entry.version:
            raise conflict("changed")
        if row and row.status == entry.status:
            continue
        saved += 1
        if row:
            if not body.reason:
                raise invalid("reason", "required")
            changes.append(f"{person.employee_number}: {row.status} to {entry.status}")
            row.status, row.recorded_by = entry.status, ctx.user.id
            row.version += 1
        else:
            ctx.db.add(
                StaffDay(
                    staff_id=person.id,
                    on=on,
                    organization_id=ctx.organization.id,
                    status=entry.status,
                    recorded_by=ctx.user.id,
                    version=1,
                )
            )
    ctx.db.flush()
    if saved:
        values: dict[str, object] = {"on": on.isoformat(), "people": saved}
        if changes:
            values |= {"reason": body.reason, "changes": "; ".join(changes)[:1000]}
        ctx.record(Event("hr_day.recorded", "success", "school", school_id, school_id, new=values))
    return day(ctx, school_id, on, campus_id)


def lines(ctx: Context, people: list[Staff], first: date, last: date) -> list[s.MonthLine]:
    """The month of many people of one school, reading what they share only once."""
    found = _records(ctx, people, first, last)
    away = leave.approved_leave(ctx, [p.id for p in people], first, last)
    memo = leave.Memo()
    return [_line(ctx, p, first, last, found, away.get(p.id, []), memo) for p in people]


def line(ctx: Context, person: Staff, first: date, last: date) -> s.MonthLine:
    return lines(ctx, [person], first, last)[0]


def _line(
    ctx: Context,
    person: Staff,
    first: date,
    last: date,
    found: dict,  # type: ignore[type-arg]
    requests: list[StaffLeave],
    memo: leave.Memo,
) -> s.MonthLine:
    """One person's month. A working day with no record counts as worked once the month closes."""
    first_day = max(first, person.joined_on)
    last_day = min(last, person.left_on or last)
    away = leave.days_of_leave(ctx, person, first, last, requests, memo)
    working = set(leave.working_days(ctx, person, first_day, last_day, memo))
    counts = {"present": 0, "absent": 0, "half": 0, "late": 0}
    on_leave = unpaid = missing = 0
    for on in sorted(working):
        part, without_pay = away.get(on, (0, 0))
        on_leave += part
        unpaid += without_pay
        row = found.get((person.id, on))
        if row is None:
            missing += part < 100 and on <= today(ctx)
            continue
        counts[row.status] += 1
        if row.status == "absent":
            unpaid += 100 - part
        elif row.status == "half":
            unpaid += max(50 - part, 0)
    return s.MonthLine(
        staff_id=person.id,
        full_name=person.full_name,
        leave=on_leave,
        unpaid=unpaid,
        missing=missing,
        **counts,
    )


def month(ctx: Context, school_id: UUID, name: str, campus_id: UUID | None) -> s.Month:
    campuses = _campuses(ctx, school_id, campus_id)
    first, last = month_range(name)
    people = employed(ctx, school_id, campuses, first, last)
    closed = closed_campuses(ctx, school_id, first)
    return s.Month(
        month=name,
        closed=bool(campuses) and set(campuses) <= closed,
        items=lines(ctx, people, first, last),
    )


def close(
    ctx: Context, school_id: UUID, name: str, campus_id: UUID | None, body: s.MonthClose
) -> s.Month:
    campuses = _campuses(ctx, school_id, campus_id)
    reach.require_active_school(ctx, school_id)
    reach.lock(ctx, school_id)
    first, last = month_range(name)
    if last > today(ctx):
        raise conflict("month_not_over")
    open_ = [c for c in campuses if c not in closed_campuses(ctx, school_id, first)]
    if not open_:
        raise conflict("month_closed")
    people = employed(ctx, school_id, open_, first, last)
    if not body.confirm_missing and any(x.missing for x in lines(ctx, people, first, last)):
        raise conflict("days_missing")
    for campus in open_:
        ctx.db.add(
            AttendanceMonth(
                id=uuid7(),
                organization_id=ctx.organization.id,
                school_id=school_id,
                campus_id=campus,
                month=first,
                closed_by=ctx.user.id,
            )
        )
    ctx.db.flush()
    ctx.record(
        Event("hr_month.closed", "success", "school", school_id, school_id, new={"month": name})
    )
    return month(ctx, school_id, name, campus_id)


# Changes to a closed month


def _change(row: StaffDayChange, person: Staff) -> s.DayChange:
    return s.DayChange(
        id=row.id,
        staff_id=person.id,
        full_name=person.full_name,
        on=row.on,
        old=cast("s.DayState | None", row.old),
        new=cast(s.DayState, row.new),
        reason=row.reason,
        approved=row.approved,
    )


def changes(ctx: Context, school_id: UUID) -> s.DayChanges:
    campuses = _campuses(ctx, school_id, None)
    query = (
        select(StaffDayChange, Staff)
        .join(Staff, Staff.id == StaffDayChange.staff_id)
        .where(Staff.school_id == school_id, Staff.campus_id.in_(campuses))
        .order_by(StaffDayChange.approved.is_not(None), StaffDayChange.id.desc())
        .limit(200)
    )
    return s.DayChanges(items=[_change(c, p) for c, p in ctx.db.execute(query).tuples()])


def ask_change(ctx: Context, staff_id: UUID, body: s.DayChangeAsk) -> s.DayChange:
    person = reach.person(ctx, staff_id, CODE)
    reach.require_active_school(ctx, person.school_id)
    reach.lock(ctx, person.school_id)
    person = reach.person(ctx, staff_id, CODE)
    if person.campus_id not in closed_campuses(ctx, person.school_id, body.on):
        raise conflict("month_open")
    if body.on < person.joined_on or (person.left_on and body.on > person.left_on):
        raise invalid("on", "invalid")
    waiting = select(StaffDayChange.id).where(
        StaffDayChange.staff_id == staff_id,
        StaffDayChange.on == body.on,
        StaffDayChange.approved.is_(None),
    )
    if ctx.db.scalars(waiting).first():
        raise conflict("changed")
    now = ctx.db.get(StaffDay, (staff_id, body.on))
    if now and now.status == body.status:
        raise invalid("status", "invalid")
    row = StaffDayChange(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=person.school_id,
        staff_id=staff_id,
        on=body.on,
        old=now.status if now else None,
        new=body.status,
        reason=body.reason,
        asked_by=ctx.user.id,
        version=1,
    )
    ctx.db.add(row)
    ctx.db.flush()
    record(
        ctx, person, "hr_day_change.asked",
        on=body.on.isoformat(), status=body.status, reason=body.reason,
    )  # fmt: skip
    return _change(row, person)


def decide_change(ctx: Context, change_id: UUID, body: s.Approval) -> s.DayChange:
    row = ctx.db.get(StaffDayChange, change_id)
    if row is None:
        raise not_found()
    reach.lock(ctx, row.school_id)
    row = ctx.db.get(StaffDayChange, change_id, with_for_update=True)
    if row is None:
        raise not_found()
    person = reach.person(ctx, row.staff_id, CODE)
    reach.require_active_school(ctx, person.school_id)
    if ctx.user.id in (row.asked_by, person.user_id):
        raise conflict("own_request")
    if row.approved is not None:
        raise conflict("already_decided")
    row.approved, row.decided_by, row.note = body.approve, ctx.user.id, body.note or None
    row.version += 1
    if body.approve:
        now = ctx.db.get(StaffDay, (row.staff_id, row.on))
        if now:
            now.status, now.recorded_by = row.new, ctx.user.id
            now.version += 1
        else:
            ctx.db.add(
                StaffDay(
                    staff_id=row.staff_id,
                    on=row.on,
                    organization_id=ctx.organization.id,
                    status=row.new,
                    recorded_by=ctx.user.id,
                    version=1,
                )
            )
    ctx.db.flush()
    record(
        ctx, person, "hr_day_change.decided",
        on=row.on.isoformat(), status=row.new, approved=body.approve,
    )  # fmt: skip
    return _change(row, person)


def my_month(ctx: Context, name: str) -> s.Month:
    person = reach.own(ctx)
    first, last = month_range(name)
    closed = person.campus_id in closed_campuses(ctx, person.school_id, first)
    return s.Month(month=name, closed=closed, items=[line(ctx, person, first, last)])
