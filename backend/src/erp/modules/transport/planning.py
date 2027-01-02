"""Routes, stops and who rides (story 2)."""

from collections.abc import Iterable
from datetime import date
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from erp.core import paging
from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.students import public as students
from erp.modules.transport import charges, reach
from erp.modules.transport import schemas as s
from erp.modules.transport.models import (
    DIRECTIONS,
    Allocation,
    Crew,
    Route,
    Stop,
    Vehicle,
)


def stop_of(row: Allocation, direction: str) -> UUID | None:
    return row.board_stop_id if direction == "morning" else row.leave_stop_id


def busiest(rows: Iterable[Allocation], first: date) -> int:
    """The most students on the route at once in either direction, from a day on."""
    rows = [r for r in rows if r.ends_on is None or r.ends_on >= first]
    days = {first} | {r.starts_on for r in rows if r.starts_on > first}
    return max(
        (
            sum(
                1
                for r in rows
                if stop_of(r, direction)
                and r.starts_on <= day
                and (r.ends_on is None or r.ends_on >= day)
            )
            for day in days
            for direction in DIRECTIONS
        ),
        default=0,
    )


def _allocations(ctx: Context, route_id: UUID) -> list[Allocation]:
    return list(ctx.db.scalars(select(Allocation).where(Allocation.route_id == route_id)))


def riders_of(ctx: Context, route_id: UUID) -> int:
    return busiest(_allocations(ctx, route_id), academics.today(ctx))


def most_riders(ctx: Context, vehicle_id: UUID) -> int:
    routes = ctx.db.scalars(select(Route.id).where(Route.vehicle_id == vehicle_id))
    return max((riders_of(ctx, r) for r in routes), default=0)


def stops_of(ctx: Context, route_ids: Iterable[UUID]) -> dict[UUID, list[Stop]]:
    found: dict[UUID, list[Stop]] = {r: [] for r in route_ids}
    query = select(Stop).where(Stop.route_id.in_(found), Stop.status == "active")
    for stop in ctx.db.scalars(query.order_by(Stop.position)):
        found[stop.route_id].append(stop)
    return found


def _stop(row: Stop) -> dict[str, Any]:
    names = ("id", "name", "morning_at", "afternoon_at")
    return {n: getattr(row, n) for n in names}


def _shown(ctx: Context, rows: list[Route]) -> list[dict[str, Any]]:
    stops = stops_of(ctx, [r.id for r in rows])
    query = select(Vehicle.id, Vehicle.seats).where(Vehicle.id.in_([r.vehicle_id for r in rows]))
    seats = {i: n for i, n in ctx.db.execute(query)}
    names = ("id", "campus_id", "name", "vehicle_id", "driver_id", "attendant_id", "status")
    return [
        {
            **{n: getattr(r, n) for n in names},
            "version": r.version,
            "stops": [_stop(p) for p in stops[r.id]],
            "seats": seats.get(r.vehicle_id) if r.vehicle_id else None,
            "students": riders_of(ctx, r.id),
        }
        for r in rows
    ]


def routes(ctx: Context, school_id: UUID) -> dict[str, Any]:
    places = reach.school(ctx, school_id, reach.VIEW)
    query = select(Route).where(Route.school_id == school_id, Route.campus_id.in_(places))
    return {"items": _shown(ctx, list(ctx.db.scalars(query.order_by(Route.name))))}


def _choose(ctx: Context, school_id: UUID, campus_id: UUID, body: s.RouteWrite) -> None:
    """The vehicle and crew are of the same campus and fit the place they are put in."""
    if body.vehicle_id:
        vehicle = ctx.db.get(Vehicle, body.vehicle_id)
        if not vehicle or (vehicle.school_id, vehicle.campus_id) != (school_id, campus_id):
            raise invalid("vehicle_id", "unknown")
    for field, kind, crew_id in (
        ("driver_id", "driver", body.driver_id),
        ("attendant_id", "attendant", body.attendant_id),
    ):
        if crew_id:
            crew = ctx.db.get(Crew, crew_id)
            if not crew or (crew.school_id, crew.campus_id, crew.kind) != (
                school_id,
                campus_id,
                kind,
            ):
                raise invalid(field, "unknown")


def save_route(
    ctx: Context, school_id: UUID | None, route_id: UUID | None, body: s.RouteWrite
) -> dict[str, Any]:
    if route_id:
        row = reach.route(ctx, route_id, lock=True)
        school_id = row.school_id
        if row.version != body.version:
            raise conflict("changed")
    else:
        assert school_id is not None  # noqa: S101  one of the two is given
        row = Route(id=uuid7(), organization_id=ctx.organization.id, school_id=school_id, version=0)
    reach.place(ctx, school_id, body.campus_id, reach.MANAGE)
    riders = riders_of(ctx, row.id) if route_id else 0
    if route_id and riders and body.campus_id != row.campus_id:
        raise conflict("in_use")
    if riders and body.status == "inactive":
        raise conflict("in_use")
    _choose(ctx, school_id, body.campus_id, body)
    if body.vehicle_id:
        vehicle = ctx.db.get(Vehicle, body.vehicle_id)
        if vehicle and vehicle.seats < riders:
            raise conflict("no_seat")
    # Putting a vehicle or person with an ended paper on the route needs a reason (story 1).
    new_vehicle = body.vehicle_id if body.vehicle_id != row.vehicle_id else None
    new_crew = [
        new
        for new, old in ((body.driver_id, row.driver_id), (body.attendant_id, row.attendant_id))
        if new != old
    ]
    off_road = bool(new_vehicle) and bool(
        ctx.db.scalar(select(Vehicle.off_road).where(Vehicle.id == new_vehicle))
    )
    if not body.reason and (off_road or reach.expired(ctx, new_vehicle, new_crew)):
        raise invalid("reason", "required")
    for name in ("campus_id", "name", "vehicle_id", "driver_id", "attendant_id", "status"):
        setattr(row, name, getattr(body, name))
    row.version += 1
    try:
        with ctx.db.begin_nested():
            ctx.db.add(row)
            ctx.db.flush()
    except IntegrityError as taken:
        raise invalid("name", "taken") from taken
    reach.record(
        ctx,
        "transport_route.saved",
        school_id,
        row.campus_id,
        name=row.name,
        status=row.status,
        reason=body.reason,
    )
    return _shown(ctx, [row])[0]


def save_stops(ctx: Context, route_id: UUID, body: s.StopsSave) -> dict[str, Any]:
    route = reach.route(ctx, route_id, lock=True)
    if route.version != body.version:
        raise conflict("changed")
    existing = {p.id: p for p in stops_of(ctx, [route.id])[route.id]}
    kept = {p.id for p in body.stops if p.id}
    if kept - existing.keys():
        raise invalid("stops", "unknown")
    gone = existing.keys() - kept
    if gone:
        today = academics.today(ctx)
        for row in _allocations(ctx, route.id):
            if (row.ends_on is None or row.ends_on >= today) and gone & {
                row.board_stop_id,
                row.leave_stop_id,
            }:
                raise conflict("in_use")
    for stop_id in gone:
        existing[stop_id].status = "removed"
    for position, item in enumerate(body.stops, start=1):
        stop = existing[item.id] if item.id else None
        if stop is None:
            stop = Stop(id=uuid7(), organization_id=ctx.organization.id, route_id=route.id)
            ctx.db.add(stop)
        stop.position, stop.name = position, item.name
        stop.morning_at, stop.afternoon_at = item.morning_at, item.afternoon_at
        stop.status = "active"
    route.version += 1
    ctx.db.flush()
    reach.record(
        ctx,
        "transport_stops.saved",
        route.school_id,
        route.campus_id,
        name=route.name,
        stops=len(body.stops),
    )
    return _shown(ctx, [route])[0]


# Allocations


def _allocation(row: Allocation, student: str, route: str) -> dict[str, Any]:
    names = ("id", "student_id", "route_id", "board_stop_id", "leave_stop_id")
    return {
        **{n: getattr(row, n) for n in names},
        "starts_on": row.starts_on,
        "ends_on": row.ends_on,
        "version": row.version,
        "student_name": student,
        "route_name": route,
    }


def allocations(
    ctx: Context, school_id: UUID, route_id: UUID | None, cursor: str | None
) -> dict[str, Any]:
    places = reach.school(ctx, school_id, reach.VIEW)
    query = (
        select(Allocation)
        .join(Route, Route.id == Allocation.route_id)
        .where(Allocation.school_id == school_id, Route.campus_id.in_(places))
    )
    if route_id:
        query = query.where(Allocation.route_id == route_id)
    rows, following = paging.page(ctx.db, query, Allocation.id, cursor, 100)
    names = students.names(ctx, {r.student_id for r in rows})
    found = select(Route.id, Route.name).where(Route.id.in_({r.route_id for r in rows}))
    routes_ = {i: name for i, name in ctx.db.execute(found)}
    return {
        "items": [_allocation(r, names.get(r.student_id, ""), routes_[r.route_id]) for r in rows],
        "next_cursor": following,
    }


def _result(
    ctx: Context, row: Allocation, route: Route, charged: int, asked: int
) -> dict[str, Any]:
    name = students.names(ctx, [row.student_id]).get(row.student_id, "")
    if charged or asked:
        reach.record(
            ctx,
            "transport_charges.made",
            route.school_id,
            route.campus_id,
            charged=charged,
            reversals_asked=asked,
        )
    return {
        "allocation": _allocation(row, name, route.name),
        "charged": charged,
        "reversals_asked": asked,
    }


def allocate(ctx: Context, school_id: UUID, body: s.AllocationWrite) -> dict[str, Any]:
    reach.school(ctx, school_id, reach.MANAGE)
    route = ctx.db.get(Route, body.route_id)
    if route is None or route.school_id != school_id:
        raise invalid("route_id", "unknown")
    route = reach.route(ctx, route.id, lock=True)
    if route.status != "active":
        raise invalid("route_id", "unknown")
    stops = {p.id for p in stops_of(ctx, [route.id])[route.id]}
    wanted = {"morning": body.board_stop_id, "afternoon": body.leave_stop_id}
    if not any(wanted.values()):
        raise invalid("board_stop_id", "required")
    for field, stop_id in (
        ("board_stop_id", body.board_stop_id),
        ("leave_stop_id", body.leave_stop_id),
    ):
        if stop_id and stop_id not in stops:
            raise invalid(field, "unknown")
    students.lock(ctx, [body.student_id])
    rider = students.riders(ctx, [body.student_id], body.starts_on).get(body.student_id)
    if rider is None or (rider.school_id, rider.campus_id) != (school_id, route.campus_id):
        raise invalid("student_id", "unknown")
    others = ctx.db.scalars(select(Allocation).where(Allocation.student_id == body.student_id))
    for other in others:
        ended = other.ends_on is not None and (
            other.ends_on < body.starts_on or other.ends_on < other.starts_on
        )
        if not ended and any(wanted[d] and stop_of(other, d) for d in DIRECTIONS):
            raise conflict("overlaps")
    row = Allocation(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=school_id,
        version=1,
        **body.model_dump(),
    )
    if route.vehicle_id:
        vehicle = ctx.db.get(Vehicle, route.vehicle_id)
        if vehicle and busiest([*_allocations(ctx, route.id), row], row.starts_on) > vehicle.seats:
            raise conflict("no_seat")
    ctx.db.add(row)
    ctx.db.flush()
    reach.record(
        ctx,
        "transport_allocation.saved",
        school_id,
        route.campus_id,
        route=route.name,
        starts_on=row.starts_on.isoformat(),
        ends_on=None,
    )
    charged, asked = charges.apply(ctx, school_id, row.student_id, row.starts_on, required=row)
    return _result(ctx, row, route, charged, asked)


def end(ctx: Context, allocation_id: UUID, body: s.AllocationEnd) -> dict[str, Any]:
    query = select(Allocation).where(Allocation.id == allocation_id).with_for_update()
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    route = reach.route(ctx, row.route_id)
    if row.version != body.version:
        raise conflict("changed")
    # The day before the start means it never ran.
    if (row.starts_on - body.ends_on).days > 1:
        raise invalid("ends_on", "before_start")
    if row.ends_on is not None and body.ends_on > row.ends_on:
        raise invalid("ends_on", "too_late")
    students.lock(ctx, [row.student_id])
    row.ends_on = body.ends_on
    row.version += 1
    ctx.db.flush()
    reach.record(
        ctx,
        "transport_allocation.saved",
        route.school_id,
        route.campus_id,
        route=route.name,
        starts_on=row.starts_on.isoformat(),
        ends_on=row.ends_on.isoformat(),
    )
    after = date.fromordinal(body.ends_on.toordinal() + 1)
    charged, asked = charges.apply(ctx, route.school_id, row.student_id, after)
    return _result(ctx, row, route, charged, asked)
