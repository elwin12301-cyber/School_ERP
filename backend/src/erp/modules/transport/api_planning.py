"""Routes, stops, allocations and charges. See specs/011-transport/contracts/openapi.yaml."""

from uuid import UUID

from erp.core.paging import Cursor
from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.transport import charges, planning
from erp.modules.transport import schemas as s

router = secure_router("Transport")
BASE = "/transport/schools/{school_id}"


@router.get(
    BASE + "/routes",
    operation_id="listTransportRoutes",
    openapi_extra=allow("transport.view"),
    response_model=s.RouteList,
)
def list_transport_routes(ctx: Ctx, school_id: UUID) -> object:
    """Routes and their stops."""
    return planning.routes(ctx, school_id)


@router.post(
    BASE + "/routes",
    operation_id="addTransportRoute",
    openapi_extra=allow("transport.manage"),
    response_model=s.Route,
    status_code=201,
)
def add_transport_route(ctx: Ctx, school_id: UUID, body: s.RouteWrite) -> object:
    """Add a route."""
    return planning.save_route(ctx, school_id, None, body)


@router.put(
    "/transport/routes/{route_id}",
    operation_id="changeTransportRoute",
    openapi_extra=allow("transport.manage"),
    response_model=s.Route,
)
def change_transport_route(ctx: Ctx, route_id: UUID, body: s.RouteWrite) -> object:
    """Change a route."""
    return planning.save_route(ctx, None, route_id, body)


@router.put(
    "/transport/routes/{route_id}/stops",
    operation_id="saveStops",
    openapi_extra=allow("transport.manage"),
    response_model=s.Route,
)
def save_stops(ctx: Ctx, route_id: UUID, body: s.StopsSave) -> object:
    """The stops, in order."""
    return planning.save_stops(ctx, route_id, body)


@router.get(
    BASE + "/allocations",
    operation_id="listAllocations",
    openapi_extra=allow("transport.view"),
    response_model=s.AllocationList,
)
def list_allocations(
    ctx: Ctx, school_id: UUID, route_id: UUID | None = None, cursor: Cursor = None
) -> object:
    """Who rides."""
    return planning.allocations(ctx, school_id, route_id, cursor)


@router.post(
    BASE + "/allocations",
    operation_id="allocate",
    openapi_extra=allow("transport.manage"),
    response_model=s.ChargeResult,
    status_code=201,
)
def allocate(ctx: Ctx, school_id: UUID, body: s.AllocationWrite) -> object:
    """Put a student on a route."""
    return planning.allocate(ctx, school_id, body)


@router.post(
    "/transport/allocations/{allocation_id}/end",
    operation_id="endAllocation",
    openapi_extra=allow("transport.manage"),
    response_model=s.ChargeResult,
)
def end_allocation(ctx: Ctx, allocation_id: UUID, body: s.AllocationEnd) -> object:
    """Stop using a route."""
    return planning.end(ctx, allocation_id, body)


@router.get(
    BASE + "/amounts",
    operation_id="getStopAmounts",
    openapi_extra=allow("transport.fees"),
    response_model=s.Amounts,
)
def get_stop_amounts(ctx: Ctx, school_id: UUID, year_id: UUID) -> object:
    """The amount of each stop for a year."""
    return charges.amounts(ctx, school_id, year_id)


@router.put(
    BASE + "/amounts/{year_id}",
    operation_id="saveStopAmounts",
    openapi_extra=allow("transport.fees"),
    response_model=s.Amounts,
)
def save_stop_amounts(ctx: Ctx, school_id: UUID, year_id: UUID, body: s.AmountsSave) -> object:
    """Set the amounts."""
    return charges.save_amounts(ctx, school_id, year_id, body)


@router.get(
    BASE + "/mismatches",
    operation_id="listTransportMismatches",
    openapi_extra=allow("transport.fees"),
    response_model=s.Mismatches,
)
def list_transport_mismatches(ctx: Ctx, school_id: UUID) -> object:
    """Charges that do not match."""
    return charges.mismatches(ctx, school_id)


@router.post(
    BASE + "/mismatches/charge",
    operation_id="chargeTransport",
    openapi_extra=allow("transport.fees"),
    response_model=s.Charged,
)
def charge_transport(ctx: Ctx, school_id: UUID, body: s.ChargeAgain) -> object:
    """Charge what is missing."""
    return charges.charge_again(ctx, school_id, body)
