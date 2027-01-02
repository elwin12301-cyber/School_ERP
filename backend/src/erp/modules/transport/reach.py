"""Who may see and change what in transport (contracts/permissions.md).

Whatever is outside a person's view, and everything of a school that has not turned transport on,
looks as if it did not exist.
"""

from typing import Any
from uuid import UUID

from sqlalchemy import func, select

from erp.core.errors import conflict, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.access import public as access
from erp.modules.audit.public import Event
from erp.modules.transport.models import Crew, Paper, Route, Settings, Vehicle

VIEW, MANAGE, FEES = "transport.view", "transport.manage", "transport.fees"


def settings(ctx: Context, school_id: UUID) -> Settings:
    """The school's settings. Until the first change they are the usual ones, with version 0."""
    query = select(Settings).where(Settings.school_id == school_id)
    return ctx.db.scalars(query).one_or_none() or Settings(
        school_id=school_id,
        organization_id=ctx.organization.id,
        enabled=False,
        fee_head_id=None,
        one_way_percent=100,
        warning_days=30,
        version=0,
    )


def enabled(ctx: Context, school_id: UUID) -> Settings:
    found = settings(ctx, school_id)
    if not found.enabled:
        raise not_found()
    return found


def campuses(ctx: Context, school_id: UUID, code: str) -> list[UUID]:
    """Campuses of a school where the person holds a permission."""
    return [
        c
        for c, s in ctx.grants.hierarchy.campus_schools.items()
        if s == school_id and ctx.grants.allows(code, access.campus(s, c))
    ]


def school(ctx: Context, school_id: UUID, code: str, *, on: bool = True) -> list[UUID]:
    """Before an operation on a school. Returns the campuses the person reaches."""
    found = campuses(ctx, school_id, code)
    if school_id not in ctx.grants.hierarchy.school_names or not found:
        raise not_found()
    if on:
        enabled(ctx, school_id)
    return found


def whole_school(ctx: Context, school_id: UUID, code: str, *, on: bool = True) -> Settings:
    if school_id not in ctx.grants.hierarchy.school_names or not ctx.grants.holds_in_school(
        code, school_id
    ):
        raise not_found()
    if not on:
        access.require(ctx.grants, code, access.school(school_id))
        return settings(ctx, school_id)
    found = enabled(ctx, school_id)
    access.require(ctx.grants, code, access.school(school_id))
    return found


def place(ctx: Context, school_id: UUID, campus_id: UUID, code: str) -> None:
    """The person holds the permission at this campus of the school."""
    if campus_id not in school(ctx, school_id, code):
        raise not_found()
    if school_id not in ctx.grants.hierarchy.active_schools:
        raise conflict("school_suspended")


def _item[T: (Vehicle, Crew, Route)](
    ctx: Context, model: type[T], item_id: UUID, code: str, lock: bool
) -> T:
    query = select(model).where(model.id == item_id)
    if lock:
        query = query.with_for_update()
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    place(ctx, row.school_id, row.campus_id, code)
    return row


def vehicle(ctx: Context, item_id: UUID, code: str = MANAGE, *, lock: bool = False) -> Vehicle:
    return _item(ctx, Vehicle, item_id, code, lock)


def crew(ctx: Context, item_id: UUID, code: str = MANAGE, *, lock: bool = False) -> Crew:
    return _item(ctx, Crew, item_id, code, lock)


def route(ctx: Context, item_id: UUID, code: str = MANAGE, *, lock: bool = False) -> Route:
    return _item(ctx, Route, item_id, code, lock)


def record(
    ctx: Context, action: str, school_id: UUID, campus_id: UUID | None = None, **values: Any
) -> None:
    ctx.record(
        Event(
            action,
            target_type="school",
            target_id=school_id,
            school_id=school_id,
            campus_id=campus_id,
            new=values,
        )
    )


def latest() -> Any:
    """A paper that a newer one of the same kind has replaced no longer counts."""
    newer = Paper.__table__.alias("newer")
    return ~(
        select(newer.c.id)
        .where(
            newer.c.vehicle_id.is_not_distinct_from(Paper.vehicle_id),
            newer.c.crew_id.is_not_distinct_from(Paper.crew_id),
            func.lower(newer.c.kind) == func.lower(Paper.kind),
            newer.c.ends_on > Paper.ends_on,
        )
        .exists()
    )


def expired(ctx: Context, vehicle_id: UUID | None, crew_ids: list[UUID | None]) -> bool:
    """Whether the vehicle or a crew member has a paper that has ended."""
    owners = []
    if vehicle_id:
        owners.append(Paper.vehicle_id == vehicle_id)
    owners += [Paper.crew_id == c for c in crew_ids if c]
    today = academics.today(ctx)
    return any(
        ctx.db.scalar(select(Paper.id).where(owner, Paper.ends_on < today, latest()).limit(1))
        for owner in owners
    )
