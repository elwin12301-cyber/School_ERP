"""What other modules may use from attendance."""

from collections.abc import Collection
from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import select

from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import YearInfo
from erp.modules.attendance import rules
from erp.modules.attendance.models import LeaveRequest, Mark, Register
from erp.modules.attendance.reach import day_kind, school_days
from erp.modules.attendance.reports import totals
from erp.modules.attendance.requests import ask, of_child, waiting, withdraw
from erp.modules.students import public as students
from erp.modules.students.public import Child

__all__ = [
    "absent",
    "answered",
    "ask",
    "days_off",
    "of_child",
    "of_month",
    "of_year",
    "on_day",
    "staff_calendar",
    "totals",
    "waiting",
    "withdraw",
]


def days_off(
    ctx: Context,
    year: YearInfo,
    campus_ids: Collection[UUID],
    dates: Collection[tuple[UUID, date]],
) -> set[tuple[UUID, date]]:
    """Those dates of a class that are not school days at one of the campuses."""
    days = school_days(ctx, year)
    return {
        (class_id, on)
        for class_id, on in dates
        if any(not days.counts(on, campus_id, class_id) for campus_id in campus_ids)
    }


def staff_calendar(
    ctx: Context, school_id: UUID, campus_id: UUID, first: date, last: date
) -> tuple[set[date], set[date]]:
    """Holidays and extra working days of a campus, for staff (feature 009).

    Days given to some classes only are school days for the staff, and weekly offs of students
    are not theirs, so only entries for the whole campus or school are read.
    """
    holidays: set[date] = set()
    working: set[date] = set()
    for year in academics.years_of(ctx, school_id):
        start, end = max(first, year.starts_on), min(last, year.ends_on)
        if start > end:
            continue
        for entry in school_days(ctx, year).entries:
            if entry.class_ids or entry.campus_id not in (None, campus_id):
                continue
            found = working if entry.kind == "working_day" else holidays
            begin, until = max(start, entry.starts_on), min(end, entry.ends_on)
            if begin <= until:
                found.update(rules.days_between(begin, until))
    return holidays, working


# For families (feature 007). Only the portal makes a `Child`.


def _days(ctx: Context, child: Child, first: date, last: date) -> list[dict[str, Any]]:
    """Each day on which the child has a place. Days to come are shown only if they are free."""
    places = students.places_of(ctx, child, first, last)
    sections = academics.sections(ctx, {section for _, _, section in places})
    years = {x.year.id: x.year for x in sections.values()}
    calendars = {i: school_days(ctx, year) for i, year in years.items()}
    marks: dict[tuple[UUID, date], str] = {
        (section, on): status
        for section, on, status in ctx.db.execute(
            select(Register.section_id, Register.on, Mark.status)
            .join(Mark, Mark.register_id == Register.id)
            .where(
                Mark.student_id == child.student_id,
                Register.section_id.in_(sections),
                Register.on.between(first, last),
            )
        )
    }
    now, result = academics.today(ctx), []
    for starts, ends, id_ in places:
        section = sections[id_]
        for on in rules.days_between(max(starts, first), min(ends, last)):
            kind = day_kind(calendars[section.year.id], section, on)[0]
            if kind != "school_day":
                result.append({"on": on, "status": "day_off"})
            elif on <= now:
                result.append({"on": on, "status": marks.get((id_, on), "not_recorded")})
    return result


def of_year(ctx: Context, child: Child, on: date) -> dict[str, Any]:
    """Days attended and held from the start of the year of a date, as staff see them."""
    found = [y for y in academics.years_of(ctx, child.school_id) if y.starts_on <= on <= y.ends_on]
    now, nothing = academics.today(ctx), {"attended": 0, "held": 0, "percent": None}
    for year in found:
        days = totals(ctx, year, [child.student_id], now).get(child.student_id)
        if days:
            return days
    return nothing


def of_month(ctx: Context, child: Child, month: str | None) -> dict[str, Any]:
    month = month or f"{academics.today(ctx):%Y-%m}"
    dates = rules.month_days(month)
    days = _days(ctx, child, dates[0], dates[-1])
    year_of = min(max(academics.today(ctx), dates[0]), dates[-1])
    return {"month": month, "days": days, **of_year(ctx, child, year_of)}


def on_day(ctx: Context, child: Child, on: date) -> str | None:
    """Nothing if it was not recorded, or if it is a day off."""
    found = [d["status"] for d in _days(ctx, child, on, on)]
    return found[0] if found and found[0] not in ("not_recorded", "day_off") else None


# For notices to families (feature 010). Asked again at the time of sending.


def absent(ctx: Context, student_id: UUID, on: date) -> bool:
    """Whether the student is marked absent on that day now."""
    query = (
        select(Mark.student_id)
        .join(Register, Register.id == Mark.register_id)
        .where(Mark.student_id == student_id, Register.on == on, Mark.status == "absent")
    )
    return ctx.db.scalars(query).first() is not None


def away(ctx: Context, student_ids: Collection[UUID], on: date) -> set[UUID]:
    """Those marked absent or on leave that day, or whose leave was accepted (feature 011)."""
    marked = (
        select(Mark.student_id)
        .join(Register, Register.id == Mark.register_id)
        .where(Mark.student_id.in_(student_ids), Register.on == on,
               Mark.status.in_(("absent", "leave")))
    )  # fmt: skip
    asked = select(LeaveRequest.student_id).where(
        LeaveRequest.student_id.in_(student_ids), LeaveRequest.status == "accepted",
        LeaveRequest.first_day <= on, LeaveRequest.last_day >= on,
    )  # fmt: skip
    return set(ctx.db.scalars(marked)) | set(ctx.db.scalars(asked))


def answered(ctx: Context, leave_request_id: UUID) -> tuple[UUID, UUID, date] | None:
    """School, student and first day of a request that was accepted or refused."""
    row = ctx.db.get(LeaveRequest, leave_request_id)
    if row is None or row.status not in ("accepted", "refused"):
        return None
    return row.school_id, row.student_id, row.first_day
