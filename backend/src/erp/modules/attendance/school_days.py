"""Settings of a school, weekly days off, holidays and extra working days (Story 2)."""

from collections.abc import Callable
from datetime import date
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import delete, select

from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import YearInfo
from erp.modules.access import public as access
from erp.modules.attendance import reach
from erp.modules.attendance import schemas as s
from erp.modules.attendance.models import (
    AttendanceSettings,
    CalendarDay,
    CalendarDayClass,
    Register,
    SchoolDayYear,
    WeeklyDayOff,
)
from erp.modules.audit.public import Event, changes
from erp.modules.organizations import public as organizations

SETTINGS = ("edit_days", "low_percentage")
DETAILS = ("name", "starts_on", "ends_on", "campus_id")


def _view_school(ctx: Context, school_id: UUID) -> None:
    known = school_id in ctx.grants.hierarchy.school_names
    if not known or not ctx.grants.holds_in_school("attendance.view", school_id):
        raise not_found()


def _require(ctx: Context, school_id: UUID) -> None:
    _view_school(ctx, school_id)
    access.require(ctx.grants, "attendance.settings", access.school(school_id))
    if school_id not in ctx.grants.hierarchy.active_schools:
        raise conflict("school_suspended")


def view_settings(ctx: Context, school_id: UUID) -> AttendanceSettings:
    _view_school(ctx, school_id)
    return reach.settings(ctx, school_id)


def update_settings(ctx: Context, school_id: UUID, body: s.AttendanceSettingsUpdate) -> Any:
    _require(ctx, school_id)
    academics.lock(ctx, school_id)
    row = reach.settings(ctx, school_id)
    if row.version != body.version:
        raise conflict("changed")
    before = {f: getattr(row, f) for f in SETTINGS}
    for key, value in s.given(body, "low_percentage").items():
        setattr(row, key, value)
    row.version += 1
    ctx.db.add(row)
    ctx.db.flush()
    old, new = changes(before, {f: getattr(row, f) for f in SETTINGS})
    if new:
        event = "attendance_settings.updated"
        ctx.record(Event(event, "success", "school", school_id, school_id, None, old, new))
    return row


def _described(row: CalendarDay, classes: list[UUID]) -> dict[str, Any]:
    fields = ("id", "kind", *DETAILS, "version")
    return {**{f: getattr(row, f) for f in fields}, "class_ids": sorted(classes)}


def _classes(ctx: Context, day_id: UUID) -> list[UUID]:
    row = CalendarDayClass
    return list(ctx.db.scalars(select(row.class_id).where(row.calendar_day_id == day_id)))


def view(ctx: Context, year_id: UUID) -> Any:
    year = academics.find_year(ctx, year_id)
    _view_school(ctx, year.school_id)
    version = ctx.db.scalar(select(SchoolDayYear.version).where(SchoolDayYear.year_id == year_id))
    weekly = select(WeeklyDayOff).where(WeeklyDayOff.year_id == year_id)
    days = select(CalendarDay).where(CalendarDay.year_id == year_id)
    return {
        "year_id": year_id,
        "weekly_off": [
            {"weekday": w.weekday, "weeks": w.weeks}
            for w in ctx.db.scalars(weekly.order_by(WeeklyDayOff.weekday))
        ],
        "days": [
            _described(d, _classes(ctx, d.id))
            for d in ctx.db.scalars(days.order_by(CalendarDay.starts_on, CalendarDay.name))
        ],
        "version": version or 0,
    }


def _open(ctx: Context, year_id: UUID) -> YearInfo:
    year = academics.find_year(ctx, year_id)
    _require(ctx, year.school_id)
    return academics.change_year(ctx, year_id)


def _counting(ctx: Context, year: YearInfo) -> set[UUID]:
    """Registers of the year that count now."""
    days = reach.school_days(ctx, year)
    rows = ctx.db.execute(
        select(Register.id, Register.section_id, Register.on).where(Register.year_id == year.id)
    ).all()
    sections = academics.sections(ctx, {section_id for _, section_id, _ in rows})
    return {
        id_
        for id_, section_id, on in rows
        if reach.day_kind(days, sections[section_id], on)[0] == "school_day"
    }


def _with_effect(ctx: Context, year: YearInfo, told: int, change: Callable[[], Any]) -> int:
    """Do the change, unless marked registers stop or start counting unexpectedly (FR-009)."""
    before = _counting(ctx, year)
    change()
    ctx.db.flush()
    affected = len(before ^ _counting(ctx, year))
    if affected != told:
        raise conflict("registers_affected", registers=str(affected))
    return affected


def set_weekly(ctx: Context, year_id: UUID, body: s.WeeklyOffUpdate) -> Any:
    year = _open(ctx, year_id)
    if len({w.weekday for w in body.weekly_off}) != len(body.weekly_off):
        raise invalid("weekly_off", "listed_twice")
    query = select(SchoolDayYear).where(SchoolDayYear.year_id == year_id)
    row = ctx.db.scalars(query).one_or_none()
    if (row.version if row else 0) != body.version:
        raise conflict("changed")
    old = view(ctx, year_id)["weekly_off"]

    def change() -> None:
        ctx.db.execute(delete(WeeklyDayOff).where(WeeklyDayOff.year_id == year_id))
        common = {"organization_id": ctx.organization.id, "year_id": year_id}
        ctx.db.add_all(
            WeeklyDayOff(**common, weekday=w.weekday, weeks=sorted(w.weeks))
            for w in body.weekly_off
        )
        if row:
            row.version += 1
        else:
            ctx.db.add(SchoolDayYear(**common, version=1))

    affected = _with_effect(ctx, year, body.affected_registers, change)
    result = view(ctx, year_id)
    ctx.record(
        Event(
            "school_days.updated",
            "success",
            "academic_year",
            year_id,
            year.school_id,
            old={"weekly_off": _text(old)},
            new={
                "year": year.name,
                "weekly_off": _text(result["weekly_off"]),
                "registers": affected,
            },
        )
    )
    return result


def _text(weekly: list[dict[str, Any]]) -> list[str]:
    return [f"{w['weekday']}: {','.join(map(str, w['weeks'])) or 'every'}" for w in weekly]


def _check(
    ctx: Context, year: YearInfo, first: date, last: date, campus: UUID | None, classes: set[UUID]
) -> None:
    if last < first:
        raise invalid("ends_on", "before_first")
    if first < year.starts_on or last > year.ends_on:
        raise invalid("starts_on", "outside_dates")
    if campus and ctx.grants.hierarchy.campus_schools.get(campus) != year.school_id:
        raise invalid("campus_id", "unknown")
    if not classes <= academics.class_ids(ctx, year.school_id):
        raise invalid("class_ids", "unknown")


def _limit(ctx: Context, row: CalendarDay, classes: set[UUID]) -> None:
    link = CalendarDayClass
    ctx.db.flush()
    ctx.db.execute(delete(link).where(link.calendar_day_id == row.id))
    ctx.db.add_all(
        link(
            organization_id=row.organization_id,
            school_id=row.school_id,
            calendar_day_id=row.id,
            class_id=c,
        )
        for c in classes
    )


def _values(ctx: Context, row: CalendarDay, classes: int) -> dict[str, Any]:
    names = organizations.campus_names(ctx.db, [row.campus_id]) if row.campus_id else {}
    return {
        "kind": row.kind,
        "name": row.name,
        "starts_on": row.starts_on,
        "ends_on": row.ends_on,
        "campus": names.get(row.campus_id) if row.campus_id else None,
        "classes": classes,
    }


def _record(ctx: Context, action: str, row: CalendarDay, old: Any, new: Any) -> None:
    ctx.record(
        Event(
            f"calendar_day.{action}",
            "success",
            "calendar_day",
            row.id,
            row.school_id,
            row.campus_id,
            old=old,
            new=new,
        )
    )


def add_day(ctx: Context, year_id: UUID, body: s.CalendarDayCreate) -> Any:
    year = _open(ctx, year_id)
    classes = set(body.class_ids or ())
    _check(ctx, year, body.starts_on, body.ends_on, body.campus_id, classes)
    row = CalendarDay(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=year.school_id,
        year_id=year_id,
        kind=body.kind,
        version=1,
        **{f: getattr(body, f) for f in DETAILS},
    )

    def change() -> None:
        ctx.db.add(row)
        _limit(ctx, row, classes)

    affected = _with_effect(ctx, year, body.affected_registers, change)
    new = {**_values(ctx, row, len(classes)), "year": year.name, "registers": affected}
    _record(ctx, "created", row, None, new)
    return _described(row, list(classes))


def _find(ctx: Context, day_id: UUID) -> tuple[CalendarDay, YearInfo]:
    query = select(CalendarDay).where(CalendarDay.id == day_id)
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    year = _open(ctx, row.year_id)
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    return row, year


def update_day(ctx: Context, day_id: UUID, body: s.CalendarDayUpdate) -> Any:
    row, year = _find(ctx, day_id)
    if row.version != body.version:
        raise conflict("changed")
    values = s.given(body, "campus_id")
    values.pop("affected_registers", None)
    chosen = values.pop("class_ids", None)
    known = set(_classes(ctx, day_id))
    classes = known if chosen is None else set(chosen)
    before = _values(ctx, row, len(known))

    def change() -> None:
        for key, value in values.items():
            setattr(row, key, value)
        _check(ctx, year, row.starts_on, row.ends_on, row.campus_id, classes)
        row.version += 1
        _limit(ctx, row, classes)

    affected = _with_effect(ctx, year, body.affected_registers, change)
    old, new = changes(before, _values(ctx, row, len(classes)))
    if new:
        _record(ctx, "updated", row, old, {**new, "registers": affected})
    return _described(row, list(classes))


def remove_day(ctx: Context, day_id: UUID, affected_registers: int = 0) -> None:
    row, year = _find(ctx, day_id)
    old = _values(ctx, row, len(_classes(ctx, day_id)))

    def change() -> None:
        _limit(ctx, row, set())
        ctx.db.delete(row)

    affected = _with_effect(ctx, year, affected_registers, change)
    _record(ctx, "deleted", row, {**old, "registers": affected}, None)
