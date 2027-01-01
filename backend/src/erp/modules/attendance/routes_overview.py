"""The day at a campus, and leave. See contracts/openapi.yaml."""

from datetime import date
from typing import Literal
from uuid import UUID

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.attendance import leaves, overview, reports, requests
from erp.modules.attendance import schemas as s

router = secure_router("Daily overview")


@router.get(
    "/campuses/{campus_id}/attendance",
    operation_id="getCampusDay",
    openapi_extra=allow("attendance.view"),
    response_model=s.CampusDay,
)
def get_campus_day(ctx: Ctx, campus_id: UUID, on: date | None = None) -> object:
    """Counts and unmarked sections. Without a date, today."""
    return overview.day(ctx, campus_id, on)


@router.get(
    "/campuses/{campus_id}/absences",
    operation_id="listAbsences",
    openapi_extra=allow("attendance.view"),
    response_model=list[s.Absence],
)
def list_absences(ctx: Ctx, campus_id: UUID, on: date | None = None) -> object:
    """Absent without leave, with contacts. Without a date, today."""
    return overview.absences(ctx, campus_id, on)


@router.post(
    "/sections/{section_id}/attendance/{on}/contacts",
    operation_id="recordAbsenceContact",
    openapi_extra=allow("attendance.mark"),
    status_code=201,
    response_model=s.ContactResult,
)
def record_absence_contact(ctx: Ctx, section_id: UUID, on: date, body: s.ContactCreate) -> object:
    """Record the result of contacting a guardian."""
    return overview.contact(ctx, section_id, on, body)


@router.get(
    "/campuses/{campus_id}/low-attendance",
    operation_id="listLowAttendance",
    openapi_extra=allow("attendance.view_all"),
    response_model=s.LowAttendance,
)
def list_low_attendance(
    ctx: Ctx, campus_id: UUID, year_id: UUID, class_id: UUID | None = None
) -> object:
    """Present students below the limit of the school."""
    return reports.low(ctx, campus_id, year_id, class_id)


@router.get(
    "/students/{student_id}/leaves",
    operation_id="listLeaves",
    openapi_extra=allow("attendance.view"),
    tags=["Leave"],
    response_model=list[s.Leave],
)
def list_leaves(ctx: Ctx, student_id: UUID) -> object:
    """Leave of a student, newest first."""
    return leaves.listing(ctx, student_id)


@router.post(
    "/students/{student_id}/leaves",
    operation_id="recordLeave",
    openapi_extra=allow("attendance.mark"),
    tags=["Leave"],
    status_code=201,
    response_model=s.Leave,
)
def record_leave(ctx: Ctx, student_id: UUID, body: s.LeaveCreate) -> object:
    """Record leave. Days already marked absent become leave."""
    return leaves.add(ctx, student_id, body)


@router.patch(
    "/leaves/{leave_id}",
    operation_id="updateLeave",
    openapi_extra=allow("attendance.mark"),
    tags=["Leave"],
    response_model=s.Leave,
)
def update_leave(ctx: Ctx, leave_id: UUID, body: s.LeaveUpdate) -> object:
    """Change leave. Marked days outside the new dates become absent."""
    return leaves.update(ctx, leave_id, body)


@router.post(
    "/leaves/{leave_id}/cancel",
    operation_id="cancelLeave",
    openapi_extra=allow("attendance.mark"),
    tags=["Leave"],
    response_model=s.Leave,
)
def cancel_leave(ctx: Ctx, leave_id: UUID, body: s.LeaveCancel) -> object:
    """Cancel leave. Marked days become absent."""
    return leaves.cancel(ctx, leave_id, body)


@router.get(
    "/campuses/{campus_id}/leave-requests",
    operation_id="listLeaveRequests",
    openapi_extra=allow("attendance.mark"),
    response_model=s.LeaveRequestPage,
    tags=["Leave requests"],
)
def list_leave_requests(
    ctx: Ctx,
    campus_id: UUID,
    status: Literal["waiting", "accepted", "refused", "withdrawn"] | None = None,
    cursor: str | None = None,
) -> object:
    """Requests that the person may see."""
    return requests.listing(ctx, campus_id, status, cursor)


@router.post(
    "/leave-requests/{leave_request_id}/decision",
    operation_id="decideLeaveRequest",
    openapi_extra=allow("attendance.mark"),
    response_model=s.LeaveRequest,
    tags=["Leave requests"],
)
def decide_leave_request(ctx: Ctx, leave_request_id: UUID, body: s.LeaveDecision) -> object:
    """Accept, which records the leave, or refuse."""
    return requests.decide(ctx, leave_request_id, body)
