"""Which sections a person reaches, and what they may do there (FR-001, FR-024, R4)."""

from datetime import date
from uuid import UUID

from sqlalchemy import select

from erp.core.errors import not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import SectionInfo
from erp.modules.access import public as access
from erp.modules.attendance import rules
from erp.modules.attendance.models import (
    AttendanceSettings,
    CalendarDay,
    CalendarDayClass,
    WeeklyDayOff,
)
from erp.modules.students import public as students


def own_sections(ctx: Context) -> set[UUID]:
    """Sections whose class teacher the person is today."""
    return {w.section_id for w in academics.own_work(ctx) if w.class_teacher}


def reaches(ctx: Context, section: SectionInfo, own: set[UUID]) -> bool:
    scope = access.campus(section.school_id, section.campus_id)
    if ctx.grants.allows("attendance.view_all", scope):
        return True
    return section.id in own and ctx.grants.allows("attendance.view", scope)


def view_section(ctx: Context, section_id: UUID) -> SectionInfo:
    section = academics.sections(ctx, [section_id]).get(section_id)
    if section is None or not reaches(ctx, section, own_sections(ctx)):
        raise not_found()
    return section


def may(ctx: Context, code: str, section: SectionInfo) -> bool:
    return ctx.grants.allows(code, access.campus(section.school_id, section.campus_id))


def view_student(ctx: Context, student_id: UUID, *, change: bool = False) -> students.Seen:
    """A student whose attendance the person may see, or change."""
    seen = students.see(ctx, student_id)
    if not ctx.grants.allows("attendance.view_all", seen.scope):
        now, own = academics.today(ctx), own_sections(ctx)
        mine = {s.student_id for s in students.stays(ctx, own, now, now)} if own else set()
        if student_id not in mine or not ctx.grants.allows("attendance.view", seen.scope):
            raise not_found()
    if change:
        academics.lock(ctx, seen.admission.school_id)
        seen = students.change(ctx, student_id, "attendance.mark")
    return seen


def settings(ctx: Context, school_id: UUID) -> AttendanceSettings:
    """The school's settings. Until the first change they are the usual ones, with version 0."""
    query = select(AttendanceSettings).where(AttendanceSettings.school_id == school_id)
    return ctx.db.scalars(query).one_or_none() or AttendanceSettings(
        school_id=school_id,
        organization_id=ctx.organization.id,
        edit_days=0,
        low_percentage=None,
        version=0,
    )


def school_days(ctx: Context, year: academics.YearInfo) -> rules.SchoolDays:
    weekly = ctx.db.scalars(select(WeeklyDayOff).where(WeeklyDayOff.year_id == year.id))
    limited: dict[UUID, set[UUID]] = {}
    days = ctx.db.scalars(select(CalendarDay).where(CalendarDay.year_id == year.id)).all()
    for row in ctx.db.scalars(
        select(CalendarDayClass).where(CalendarDayClass.calendar_day_id.in_([d.id for d in days]))
    ):
        limited.setdefault(row.calendar_day_id, set()).add(row.class_id)
    return rules.SchoolDays(
        year.starts_on,
        year.ends_on,
        {w.weekday: frozenset(w.weeks) for w in weekly},
        tuple(
            rules.Entry(
                d.kind,
                d.name,
                d.starts_on,
                d.ends_on,
                d.campus_id,
                frozenset(limited.get(d.id, ())),
            )
            for d in days
        ),
    )


def day_kind(days: rules.SchoolDays, section: SectionInfo, on: date) -> tuple[str, str | None]:
    return days.kind(on, section.campus_id, section.class_id)
