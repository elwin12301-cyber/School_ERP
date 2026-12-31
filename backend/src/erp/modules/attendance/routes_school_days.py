"""School days and settings. See contracts/openapi.yaml."""

from typing import Annotated
from uuid import UUID

from fastapi import Query

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.attendance import schemas as s
from erp.modules.attendance import school_days

router = secure_router("School days")


@router.get(
    "/schools/{school_id}/attendance-settings",
    operation_id="getAttendanceSettings",
    openapi_extra=allow("attendance.view"),
    response_model=s.AttendanceSettings,
)
def get_attendance_settings(ctx: Ctx, school_id: UUID) -> object:
    """Time limit and low percentage."""
    return school_days.view_settings(ctx, school_id)


@router.patch(
    "/schools/{school_id}/attendance-settings",
    operation_id="updateAttendanceSettings",
    openapi_extra=allow("attendance.settings"),
    response_model=s.AttendanceSettings,
)
def update_attendance_settings(
    ctx: Ctx, school_id: UUID, body: s.AttendanceSettingsUpdate
) -> object:
    """Change them."""
    return school_days.update_settings(ctx, school_id, body)


@router.get(
    "/academic-years/{year_id}/school-days",
    operation_id="getSchoolDays",
    openapi_extra=allow("attendance.view"),
    response_model=s.SchoolDays,
)
def get_school_days(ctx: Ctx, year_id: UUID) -> object:
    """Weekly days off, holidays and extra working days."""
    return school_days.view(ctx, year_id)


@router.put(
    "/academic-years/{year_id}/weekly-days-off",
    operation_id="setWeeklyDaysOff",
    openapi_extra=allow("attendance.settings"),
    response_model=s.SchoolDays,
)
def set_weekly_days_off(ctx: Ctx, year_id: UUID, body: s.WeeklyOffUpdate) -> object:
    """Set the weekly days off."""
    return school_days.set_weekly(ctx, year_id, body)


@router.post(
    "/academic-years/{year_id}/calendar-days",
    operation_id="addCalendarDay",
    openapi_extra=allow("attendance.settings"),
    status_code=201,
    response_model=s.CalendarDay,
)
def add_calendar_day(ctx: Ctx, year_id: UUID, body: s.CalendarDayCreate) -> object:
    """Add a holiday or an extra working day."""
    return school_days.add_day(ctx, year_id, body)


@router.patch(
    "/calendar-days/{day_id}",
    operation_id="updateCalendarDay",
    openapi_extra=allow("attendance.settings"),
    response_model=s.CalendarDay,
)
def update_calendar_day(ctx: Ctx, day_id: UUID, body: s.CalendarDayUpdate) -> object:
    """Change a holiday or working day."""
    return school_days.update_day(ctx, day_id, body)


@router.delete(
    "/calendar-days/{day_id}",
    operation_id="deleteCalendarDay",
    openapi_extra=allow("attendance.settings"),
    status_code=204,
)
def delete_calendar_day(
    ctx: Ctx, day_id: UUID, affected_registers: Annotated[int, Query(ge=0)] = 0
) -> None:
    """Delete a holiday or working day."""
    school_days.remove_day(ctx, day_id, affected_registers)
