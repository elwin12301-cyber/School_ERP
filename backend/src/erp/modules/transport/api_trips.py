"""Trips, boarding marks and what a family sees. See specs/011-transport/contracts/openapi.yaml."""

from datetime import date
from uuid import UUID

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.transport import schemas as s
from erp.modules.transport import trips

router = secure_router("Transport")
family_router = secure_router("Transport")


@router.get(
    "/transport/schools/{school_id}/trips",
    operation_id="listTrips",
    openapi_extra=allow("transport.view"),
    response_model=s.TripList,
)
def list_trips(ctx: Ctx, school_id: UUID, on: date | None = None) -> object:
    """The trips of a day."""
    return trips.listed(ctx, school_id, on)


@router.get(
    "/me/trips",
    operation_id="listMyTrips",
    openapi_extra=allow("trip.mark"),
    response_model=s.TripList,
)
def list_my_trips(ctx: Ctx) -> object:
    """Today's trips of my routes."""
    return trips.mine(ctx)


@router.post(
    "/transport/trips",
    operation_id="openTrip",
    openapi_extra=allow("session"),
    response_model=s.Trip,
)
def open_trip(ctx: Ctx, body: s.TripOpen) -> object:
    """Open a trip."""
    return trips.open_trip(ctx, body)


@router.get(
    "/transport/trips/{trip_id}",
    operation_id="getTrip",
    openapi_extra=allow("session"),
    response_model=s.Trip,
)
def get_trip(ctx: Ctx, trip_id: UUID) -> object:
    """One trip."""
    return trips.get(ctx, trip_id)


@router.put(
    "/transport/trips/{trip_id}",
    operation_id="changeTrip",
    openapi_extra=allow("transport.manage"),
    response_model=s.Trip,
)
def change_trip(ctx: Ctx, trip_id: UUID, body: s.TripChange) -> object:
    """Another vehicle or crew for the day."""
    return trips.change(ctx, trip_id, body)


@router.put(
    "/transport/trips/{trip_id}/marks",
    operation_id="markTrip",
    openapi_extra=allow("session"),
    response_model=s.Trip,
)
def mark_trip(ctx: Ctx, trip_id: UUID, body: s.MarkSave) -> object:
    """Mark a student."""
    return trips.mark(ctx, trip_id, body)


@router.post(
    "/transport/trips/{trip_id}/close",
    operation_id="closeTrip",
    openapi_extra=allow("session"),
    response_model=s.Trip,
)
def close_trip(ctx: Ctx, trip_id: UUID, body: s.VersionOnly) -> object:
    """The trip is over."""
    return trips.close(ctx, trip_id, body)


@family_router.get(
    "/family/children/{student_id}/transport",
    operation_id="getChildTransport",
    openapi_extra=allow("guardian"),
    response_model=s.FamilyTransport,
)
def get_child_transport(ctx: Ctx, student_id: UUID) -> object:
    """A child's route and marks."""
    return trips.family(ctx, student_id)
