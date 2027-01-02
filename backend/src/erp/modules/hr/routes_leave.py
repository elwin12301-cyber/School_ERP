"""Leave of staff. See contracts/openapi.yaml."""

from datetime import date
from uuid import UUID

from erp.core.paging import Cursor
from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.hr import leave
from erp.modules.hr import schemas as s

router = secure_router("Staff leave")
TYPES = "/hr/schools/{school_id}/leave-types"
BALANCES = "/hr/staff/{staff_id}/balances"


@router.get(
    TYPES,
    operation_id="listLeaveTypes",
    openapi_extra=allow("hr.view"),
    response_model=s.LeaveTypes,
)
def list_types(ctx: Ctx, school_id: UUID) -> object:
    """Leave types of a school."""
    return leave.types(ctx, school_id)


@router.put(
    TYPES, operation_id="saveLeaveType", openapi_extra=allow("hr.setup"), response_model=s.LeaveType
)
def save_type(ctx: Ctx, school_id: UUID, body: s.LeaveTypeSave) -> object:
    """Add or change one."""
    return leave.save_type(ctx, school_id, body)


@router.get(
    BALANCES, operation_id="getBalances", openapi_extra=allow("hr.leave"), response_model=s.Balances
)
def get_balances(ctx: Ctx, staff_id: UUID) -> object:
    """Balances of a person."""
    return leave.view_balances(ctx, staff_id)


@router.post(
    BALANCES,
    operation_id="adjustBalance",
    openapi_extra=allow("hr.leave"),
    response_model=s.Balances,
)
def adjust_balance(ctx: Ctx, staff_id: UUID, body: s.BalanceAdjust) -> object:
    """Add or take away days, with a reason."""
    return leave.adjust(ctx, staff_id, body)


@router.get(
    "/hr/schools/{school_id}/leaves",
    operation_id="listStaffLeaves",
    openapi_extra=allow("hr.view"),
    response_model=s.LeavePage,
)
def list_leaves(
    ctx: Ctx,
    school_id: UUID,
    status: s.LeaveStatus | None = None,
    on: date | None = None,
    cursor: Cursor = None,
) -> object:
    """Requests, and who is away on a day."""
    return leave.listing(ctx, school_id, status, on, cursor)


@router.post(
    "/hr/leaves/{leave_id}",
    operation_id="decideLeave",
    openapi_extra=allow("hr.leave"),
    response_model=s.Leave,
)
def decide_leave(ctx: Ctx, leave_id: UUID, body: s.LeaveDecide) -> object:
    """Approve, refuse or cancel."""
    return leave.decide(ctx, leave_id, body)


@router.get(
    "/me/staff/leave",
    operation_id="getMyLeave",
    openapi_extra=allow("session"),
    response_model=s.LeavePage,
)
def my_leave(ctx: Ctx, cursor: Cursor = None) -> object:
    """My own requests."""
    return leave.mine(ctx, cursor)


@router.post(
    "/me/staff/leave",
    operation_id="askLeave",
    openapi_extra=allow("session"),
    response_model=s.Leave,
)
def ask_leave(ctx: Ctx, body: s.LeaveAsk) -> object:
    """Ask for leave."""
    return leave.ask(ctx, body)


@router.get(
    "/me/staff/balances",
    operation_id="getMyBalances",
    openapi_extra=allow("session"),
    response_model=s.Balances,
)
def my_balances(ctx: Ctx) -> object:
    """My balances."""
    return leave.my_balances(ctx)


@router.post(
    "/me/staff/leave/count",
    operation_id="countMyLeave",
    openapi_extra=allow("session"),
    response_model=s.LeaveCount,
)
def count_my_leave(ctx: Ctx, body: s.LeaveAsk) -> object:
    """How many days a request would take."""
    return leave.count(ctx, body)


@router.post(
    "/me/staff/leave/{leave_id}/withdraw",
    operation_id="withdrawLeave",
    openapi_extra=allow("session"),
    response_model=s.Leave,
)
def withdraw_leave(ctx: Ctx, leave_id: UUID, body: s.VersionOnly) -> object:
    """Take my request back."""
    return leave.withdraw(ctx, leave_id, body)
