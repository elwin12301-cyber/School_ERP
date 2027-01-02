"""Attendance of staff. See contracts/openapi.yaml."""

from datetime import date
from uuid import UUID

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.hr import attendance
from erp.modules.hr import schemas as s

router = secure_router("Staff attendance")
DAY = "/hr/schools/{school_id}/days/{on}"
MONTH = "/hr/schools/{school_id}/months/{month}"


@router.get(
    DAY, operation_id="getStaffDay", openapi_extra=allow("hr.attendance"), response_model=s.DayList
)
def get_day(ctx: Ctx, school_id: UUID, on: date, campus_id: UUID | None = None) -> object:
    """Staff of a day."""
    return attendance.day(ctx, school_id, on, campus_id)


@router.put(
    DAY, operation_id="saveStaffDay", openapi_extra=allow("hr.attendance"), response_model=s.DayList
)
def save_day(
    ctx: Ctx, school_id: UUID, on: date, body: s.DaySave, campus_id: UUID | None = None
) -> object:
    """Record or correct a day."""
    return attendance.save_day(ctx, school_id, on, campus_id, body)


@router.get(
    MONTH,
    operation_id="getStaffMonth",
    openapi_extra=allow("hr.attendance"),
    response_model=s.Month,
)
def get_month(ctx: Ctx, school_id: UUID, month: str, campus_id: UUID | None = None) -> object:
    """A month of attendance."""
    return attendance.month(ctx, school_id, month, campus_id)


@router.post(
    MONTH,
    operation_id="closeStaffMonth",
    openapi_extra=allow("hr.attendance"),
    response_model=s.Month,
)
def close_month(
    ctx: Ctx, school_id: UUID, month: str, body: s.MonthClose, campus_id: UUID | None = None
) -> object:
    """Close the month."""
    return attendance.close(ctx, school_id, month, campus_id, body)


@router.get(
    "/hr/schools/{school_id}/day-changes",
    operation_id="listDayChanges",
    openapi_extra=allow("hr.attendance"),
    response_model=s.DayChanges,
)
def list_changes(ctx: Ctx, school_id: UUID) -> object:
    """Changes asked to closed months."""
    return attendance.changes(ctx, school_id)


@router.post(
    "/hr/staff/{staff_id}/day-changes",
    operation_id="askDayChange",
    openapi_extra=allow("hr.attendance"),
    response_model=s.DayChange,
)
def ask_change(ctx: Ctx, staff_id: UUID, body: s.DayChangeAsk) -> object:
    """Ask to change a day of a closed month."""
    return attendance.ask_change(ctx, staff_id, body)


@router.post(
    "/hr/day-changes/{change_id}",
    operation_id="decideDayChange",
    openapi_extra=allow("hr.attendance"),
    response_model=s.DayChange,
)
def decide_change(ctx: Ctx, change_id: UUID, body: s.Approval) -> object:
    """Approve or refuse a change."""
    return attendance.decide_change(ctx, change_id, body)


@router.get(
    "/me/staff/months/{month}",
    operation_id="getMyMonth",
    openapi_extra=allow("session"),
    response_model=s.Month,
)
def my_month(ctx: Ctx, month: str) -> object:
    """My attendance."""
    return attendance.my_month(ctx, month)
