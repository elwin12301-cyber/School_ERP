"""What other modules may use from transport. Nothing here checks who may ask."""

from collections.abc import Collection
from dataclasses import dataclass
from datetime import date
from uuid import UUID

from sqlalchemy import select

from erp.core.request_context import Context
from erp.modules.transport import reach, trips
from erp.modules.transport.models import Route, Trip

__all__ = ["RouteInfo", "TripInfo", "routes", "still_missed", "students_on", "trip"]


@dataclass(frozen=True)
class RouteInfo:
    id: UUID
    name: str
    school_id: UUID
    campus_id: UUID


@dataclass(frozen=True)
class TripInfo:
    route: str
    on: date
    direction: str


def routes(ctx: Context, route_ids: Collection[UUID]) -> dict[UUID, RouteInfo]:
    query = select(Route.id, Route.name, Route.school_id, Route.campus_id).where(
        Route.id.in_(route_ids)
    )
    found = [RouteInfo(*row) for row in ctx.db.execute(query)]
    return {r.id: r for r in found if reach.settings(ctx, r.school_id).enabled}


def students_on(ctx: Context, route_ids: Collection[UUID], on: date) -> set[UUID]:
    """Who rides these routes that day, in either direction."""
    return {a.student_id for a in trips.riding(ctx, list(route_ids), on)}


def trip(ctx: Context, trip_id: UUID) -> TripInfo | None:
    found = ctx.db.get(Trip, trip_id)
    route = ctx.db.get(Route, found.route_id) if found else None
    return TripInfo(route.name, found.on, found.direction) if found and route else None


def still_missed(ctx: Context, trip_id: UUID, student_id: UUID) -> bool:
    """False once a correction says the child was on board after all."""
    return trips.still_missed(ctx, trip_id, student_id)
