"""Answers the questions that academic setup asks before it changes (research R8)."""

from datetime import date
from uuid import UUID

from sqlalchemy import delete, func, select

from erp.core.errors import conflict
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.attendance.models import (
    CalendarDay,
    CalendarDayClass,
    Register,
    SchoolDayYear,
    WeeklyDayOff,
)


class AttendanceAnswers:
    def students_using(self, ctx: Context, kind: str, item_id: UUID) -> int:
        return 0  # registers stop a deletion by themselves, and never stop a section from closing

    def undecided(self, ctx: Context, closing: UUID, following: UUID, last_day: date) -> int:
        return 0

    def dates_changed(self, ctx: Context, year_id: UUID, old: tuple[date, date]) -> None:
        """Marked days and holidays must stay inside the year."""
        year = academics.find_year(ctx, year_id)
        for first, last in (
            ctx.db.execute(select(func.min(column), func.max(column)).where(owner == year_id)).one()
            for column, owner in (
                (Register.on, Register.year_id),
                (CalendarDay.starts_on, CalendarDay.year_id),
                (CalendarDay.ends_on, CalendarDay.year_id),
            )
        ):
            if first and (first < year.starts_on or last > year.ends_on):
                raise conflict("in_use")

    def became_current(self, ctx: Context, year_id: UUID) -> None:
        """Nothing depends on which year is current."""

    def year_deleted(self, ctx: Context, year_id: UUID) -> None:
        days = select(CalendarDay.id).where(CalendarDay.year_id == year_id)
        ctx.db.execute(delete(CalendarDayClass).where(CalendarDayClass.calendar_day_id.in_(days)))
        for table in (CalendarDay, WeeklyDayOff, SchoolDayYear):
            ctx.db.execute(delete(table).where(table.year_id == year_id))


academics.register(AttendanceAnswers())
