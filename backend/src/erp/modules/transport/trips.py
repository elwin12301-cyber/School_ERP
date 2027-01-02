"""Trips and who got on and off (story 4, research R5 and R6)."""

from datetime import date, timedelta
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import or_, select

from erp.core import clock, events
from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.access import public as access
from erp.modules.attendance import public as attendance
from erp.modules.identity import public as identity
from erp.modules.portal import public as portal
from erp.modules.students import public as students
from erp.modules.transport import planning, reach
from erp.modules.transport import schemas as s
from erp.modules.transport.models import (
    DIRECTIONS,
    Allocation,
    Crew,
    Mark,
    Route,
    Trip,
    Vehicle,
)

CREW = "trip.mark"


def riding(ctx: Context, route_ids: list[UUID], on: date) -> list[Allocation]:
    query = select(Allocation).where(
        Allocation.route_id.in_(route_ids),
        Allocation.starts_on <= on,
        or_(Allocation.ends_on.is_(None), Allocation.ends_on >= on),
    )
    rows = list(ctx.db.scalars(query))
    # Whoever has left the school is no longer expected, even if nobody ended the allocation.
    placed = students.riders(ctx, {r.student_id for r in rows}, on)
    return [r for r in rows if r.student_id in placed]


def _my_crew(ctx: Context) -> set[UUID]:
    query = select(Crew.id).where(Crew.user_id == ctx.user.id, Crew.status == "active")
    return set(ctx.db.scalars(query))


def _serves(ctx: Context, route: Route, trip: Trip | None, on: date) -> bool:
    """Whether the person is crew of the route that day. Only for today."""
    if on != academics.today(ctx) or not ctx.grants.allows(
        CREW, access.campus(route.school_id, route.campus_id)
    ):
        return False
    held = trip if trip is not None else route
    return bool(_my_crew(ctx) & {held.driver_id, held.attendant_id})


def _office(ctx: Context, route: Route, code: str) -> bool:
    return ctx.grants.allows(code, access.campus(route.school_id, route.campus_id))


def _reach(ctx: Context, route: Route, trip: Trip | None, on: date, code: str) -> bool:
    """Office with the permission, or crew of the day. Returns True for the office."""
    reach.enabled(ctx, route.school_id)
    if _office(ctx, route, code):
        return True
    if _serves(ctx, route, trip, on):
        return False
    raise not_found()


def _summaries(
    ctx: Context, routes: list[Route], on: date, trips: dict[tuple[UUID, str], Trip]
) -> list[dict[str, Any]]:
    rows = riding(ctx, [r.id for r in routes], on)
    marks = _latest_marks(ctx, [t.id for t in trips.values()])
    found = []
    for route in routes:
        for direction in DIRECTIONS:
            listed = {
                a.student_id
                for a in rows
                if a.route_id == route.id and planning.stop_of(a, direction)
            }
            trip = trips.get((route.id, direction))
            if not listed and trip is None:
                continue
            boarded = sum(
                1
                for (trip_id, _), mark in marks.items()
                if trip and trip_id == trip.id and mark.mark != "not_boarded"
            )
            found.append(
                {
                    "route_id": route.id,
                    "route_name": route.name,
                    "direction": direction,
                    "on": on,
                    "trip_id": trip.id if trip else None,
                    "students": len(listed),
                    "boarded": boarded,
                    "closed": bool(trip and trip.closed_at),
                }
            )
    return found


def _trips_of(ctx: Context, on: date) -> dict[tuple[UUID, str], Trip]:
    query = select(Trip).where(Trip.on == on)
    return {(t.route_id, t.direction): t for t in ctx.db.scalars(query)}


def listed(ctx: Context, school_id: UUID, on: date | None) -> dict[str, Any]:
    places = reach.school(ctx, school_id, reach.VIEW)
    on = on or academics.today(ctx)
    query = select(Route).where(
        Route.school_id == school_id, Route.campus_id.in_(places), Route.status == "active"
    )
    routes = list(ctx.db.scalars(query.order_by(Route.name)))
    return {"items": _summaries(ctx, routes, on, _trips_of(ctx, on))}


def mine(ctx: Context) -> dict[str, Any]:
    """Today's trips of the routes the person is crew of, and nothing else."""
    on = academics.today(ctx)
    crew = _my_crew(ctx)
    trips = _trips_of(ctx, on)
    routes, directions = [], set()
    for route in ctx.db.scalars(select(Route).where(Route.status == "active").order_by(Route.name)):
        if not reach.settings(ctx, route.school_id).enabled:
            continue
        if not ctx.grants.allows(CREW, access.campus(route.school_id, route.campus_id)):
            continue
        for direction in DIRECTIONS:
            held = trips.get((route.id, direction)) or route
            if crew & {held.driver_id, held.attendant_id}:
                directions.add((route.id, direction))
        if any((route.id, d) in directions for d in DIRECTIONS):
            routes.append(route)
    found = _summaries(ctx, routes, on, trips)
    return {"items": [t for t in found if (t["route_id"], t["direction"]) in directions]}


def _latest_marks(ctx: Context, trip_ids: list[UUID]) -> dict[tuple[UUID, UUID], Mark]:
    query = select(Mark).where(Mark.trip_id.in_(trip_ids)).order_by(Mark.id)
    return {(m.trip_id, m.student_id): m for m in ctx.db.scalars(query)}


def _students(ctx: Context, trip: Trip) -> dict[UUID, UUID]:
    """Who is on the list of a trip, and at which stop."""
    found = {}
    for row in riding(ctx, [trip.route_id], trip.on):
        stop_id = planning.stop_of(row, trip.direction)
        if stop_id:
            found[row.student_id] = stop_id
    return found


def _shown(ctx: Context, trip: Trip, route: Route) -> dict[str, Any]:
    on_list = _students(ctx, trip)
    stops = {p.id: p for p in planning.stops_of(ctx, [route.id])[route.id]}
    names = students.names(ctx, on_list)
    away = attendance.away(ctx, on_list, trip.on)
    marks = _latest_marks(ctx, [trip.id])
    by = identity.get_users(ctx.db, {m.by for m in marks.values()})
    items = []
    for student_id, stop_id in on_list.items():
        mark = marks.get((trip.id, student_id))
        stop = stops.get(stop_id)
        items.append(
            (
                stop.position if stop else 0,
                {
                    "student_id": student_id,
                    "name": names.get(student_id, ""),
                    "stop": stop.name if stop else "",
                    "absent": student_id in away,
                    "mark": mark.mark if mark else None,
                    "at": mark.at if mark else None,
                    "by": by[mark.by].full_name if mark and mark.by in by else None,
                },
            )
        )
    items.sort(key=lambda pair: (pair[0], str(pair[1]["name"]).casefold()))
    return {
        "id": trip.id,
        "route_id": route.id,
        "route_name": route.name,
        "on": trip.on,
        "direction": trip.direction,
        "vehicle_id": trip.vehicle_id,
        "driver_id": trip.driver_id,
        "attendant_id": trip.attendant_id,
        "closed": trip.closed_at is not None,
        "version": trip.version,
        "students": [item for _, item in items],
    }


def open_trip(ctx: Context, body: s.TripOpen) -> dict[str, Any]:
    route = ctx.db.scalars(
        select(Route).where(Route.id == body.route_id).with_for_update()
    ).one_or_none()
    if route is None:
        raise not_found()
    query = select(Trip).where(
        Trip.route_id == route.id, Trip.on == body.on, Trip.direction == body.direction
    )
    trip = ctx.db.scalars(query).one_or_none()
    _reach(ctx, route, trip, body.on, reach.MANAGE)
    if trip is None:
        if body.on > academics.today(ctx):
            raise invalid("on", "in_future")
        if route.status != "active":
            raise not_found()
        trip = Trip(
            id=uuid7(),
            organization_id=ctx.organization.id,
            route_id=route.id,
            on=body.on,
            direction=body.direction,
            vehicle_id=route.vehicle_id,
            driver_id=route.driver_id,
            attendant_id=route.attendant_id,
            version=1,
        )
        ctx.db.add(trip)
        ctx.db.flush()
    return _shown(ctx, trip, route)


def _find(ctx: Context, trip_id: UUID, *, lock: bool = False) -> tuple[Trip, Route]:
    query = select(Trip).where(Trip.id == trip_id)
    if lock:
        query = query.with_for_update()
    trip = ctx.db.scalars(query).one_or_none()
    if trip is None:
        raise not_found()
    route = ctx.db.get(Route, trip.route_id)
    if route is None:
        raise not_found()
    return trip, route


def get(ctx: Context, trip_id: UUID) -> dict[str, Any]:
    trip, route = _find(ctx, trip_id)
    _reach(ctx, route, trip, trip.on, reach.VIEW)
    return _shown(ctx, trip, route)


def change(ctx: Context, trip_id: UUID, body: s.TripChange) -> dict[str, Any]:
    """Another vehicle or crew for the day. It warns by asking a reason, and never refuses."""
    trip, route = _find(ctx, trip_id, lock=True)
    reach.place(ctx, route.school_id, route.campus_id, reach.MANAGE)
    if trip.version != body.version:
        raise conflict("changed")
    place = (route.school_id, route.campus_id)
    if body.vehicle_id:
        vehicle = ctx.db.get(Vehicle, body.vehicle_id)
        if not vehicle or (vehicle.school_id, vehicle.campus_id) != place:
            raise invalid("vehicle_id", "unknown")
    for field, kind, crew_id in (
        ("driver_id", "driver", body.driver_id),
        ("attendant_id", "attendant", body.attendant_id),
    ):
        if crew_id:
            crew = ctx.db.get(Crew, crew_id)
            if not crew or (crew.school_id, crew.campus_id, crew.kind) != (*place, kind):
                raise invalid(field, "unknown")
    trip.vehicle_id, trip.driver_id = body.vehicle_id, body.driver_id
    trip.attendant_id, trip.reason = body.attendant_id, body.reason
    trip.version += 1
    ctx.db.flush()
    reach.record(
        ctx,
        "transport_trip.changed",
        route.school_id,
        route.campus_id,
        route=route.name,
        on=trip.on.isoformat(),
        direction=trip.direction,
        reason=body.reason,
    )
    return _shown(ctx, trip, route)


def mark(ctx: Context, trip_id: UUID, body: s.MarkSave) -> dict[str, Any]:
    trip, route = _find(ctx, trip_id, lock=True)
    office = _reach(ctx, route, trip, trip.on, reach.MANAGE)
    if body.student_id not in _students(ctx, trip):
        raise invalid("student_id", "unknown")
    last = _latest_marks(ctx, [trip.id]).get((trip.id, body.student_id))
    if last and last.mark == body.mark:
        return _shown(ctx, trip, route)  # saving twice records it once
    if trip.closed_at and not (office and body.reason):
        raise conflict("trip_closed")
    ctx.db.add(
        Mark(
            id=uuid7(),
            organization_id=ctx.organization.id,
            trip_id=trip.id,
            student_id=body.student_id,
            mark=body.mark,
            at=clock.now(),
            by=ctx.user.id,
            reason=body.reason,
        )
    )
    ctx.db.flush()
    return _shown(ctx, trip, route)


def close(ctx: Context, trip_id: UUID, body: s.VersionOnly) -> dict[str, Any]:
    trip, route = _find(ctx, trip_id, lock=True)
    _reach(ctx, route, trip, trip.on, reach.MANAGE)
    if trip.version != body.version:
        raise conflict("changed")
    if trip.closed_at:
        raise conflict("trip_closed")
    trip.closed_at, trip.closed_by = clock.now(), ctx.user.id
    trip.version += 1
    ctx.db.flush()
    reach.record(
        ctx,
        "transport_trip.closed",
        route.school_id,
        route.campus_id,
        route=route.name,
        on=trip.on.isoformat(),
        direction=trip.direction,
    )
    # Only a trip of today can still worry anyone.
    if trip.on == academics.today(ctx):
        on_list = _students(ctx, trip)
        marks = _latest_marks(ctx, [trip.id])
        away = attendance.away(ctx, on_list, trip.on)
        for student_id in on_list.keys() - away:
            found = marks.get((trip.id, student_id))
            if found is None or found.mark == "not_boarded":
                events.report(
                    ctx.db,
                    "missed_bus",
                    school_id=route.school_id,
                    student_id=student_id,
                    trip_id=trip.id,
                )
    return _shown(ctx, trip, route)


def still_missed(ctx: Context, trip_id: UUID, student_id: UUID) -> bool:
    found = _latest_marks(ctx, [trip_id]).get((trip_id, student_id))
    return found is None or found.mark == "not_boarded"


# The family side. Only children the portal gives, and never another student.


def family(ctx: Context, student_id: UUID) -> dict[str, Any]:
    child = next((c for c in portal.children(ctx) if c.student_id == student_id), None)
    if child is None:
        raise not_found()
    reach.enabled(ctx, child.school_id)
    today = academics.today(ctx)
    query = (
        select(Allocation)
        .where(
            Allocation.student_id == student_id,
            Allocation.school_id == child.school_id,
            or_(Allocation.ends_on.is_(None), Allocation.ends_on >= today),
        )
        .order_by(Allocation.starts_on)
    )
    rows = list(ctx.db.scalars(query))
    rows = [r for r in rows if r.starts_on <= today] or rows[:1]
    shown: dict[str, Any] = {
        "using": bool(rows),
        "route": None,
        "vehicle": None,
        "driver": None,
        "attendant": None,
        "board": None,
        "leave": None,
        "marks": _family_marks(ctx, student_id, today),
    }
    for direction, field in (("morning", "board"), ("afternoon", "leave")):
        row = next((r for r in rows if planning.stop_of(r, direction)), None)
        if row is None:
            continue
        route = ctx.db.get(Route, row.route_id)
        stops = planning.stops_of(ctx, [row.route_id])[row.route_id]
        stop = next((p for p in stops if p.id == planning.stop_of(row, direction)), None)
        if stop:
            at = stop.morning_at if direction == "morning" else stop.afternoon_at
            shown[field] = {"stop": stop.name, "at": at}
        if route and shown["route"] is None:
            shown["route"] = route.name
            vehicle = ctx.db.get(Vehicle, route.vehicle_id) if route.vehicle_id else None
            driver = ctx.db.get(Crew, route.driver_id) if route.driver_id else None
            attendant = ctx.db.get(Crew, route.attendant_id) if route.attendant_id else None
            shown["vehicle"] = vehicle.registration if vehicle else None
            shown["driver"] = driver.name if driver else None
            shown["attendant"] = attendant.name if attendant else None
    return shown


def _family_marks(ctx: Context, student_id: UUID, today: date) -> list[dict[str, Any]]:
    """The last two weeks, one mark for each trip: the newest."""
    query = (
        select(Mark, Trip)
        .join(Trip, Trip.id == Mark.trip_id)
        .where(Mark.student_id == student_id, Trip.on >= today - timedelta(days=14))
        .order_by(Mark.id)
    )
    latest = {trip.id: (mark, trip) for mark, trip in ctx.db.execute(query)}
    items = [
        {"on": trip.on, "direction": trip.direction, "mark": mark.mark, "at": mark.at}
        for mark, trip in latest.values()
    ]
    return sorted(items, key=lambda item: item["at"], reverse=True)
