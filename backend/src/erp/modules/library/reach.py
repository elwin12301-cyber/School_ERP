"""Who may see and change what in the library (contracts/permissions.md).

Whatever is outside a person's view, and everything of a school that has not turned the library
on, looks as if it did not exist.
"""

from typing import Any
from uuid import UUID

from sqlalchemy import select

from erp.core.errors import conflict, not_found
from erp.core.request_context import Context
from erp.modules.access import public as access
from erp.modules.audit.public import Event
from erp.modules.library.models import Settings

VIEW, LEND, MANAGE, APPROVE = (
    "library.view",
    "library.lend",
    "library.manage",
    "library.approve",
)
STUDENT_RULE = {"books": 2, "days": 14, "renewals": 1, "fine_per_day": 100, "highest_fine": None}
STAFF_RULE = {"books": 5, "days": 30, "renewals": 2, "fine_per_day": 0, "highest_fine": None}


def settings(ctx: Context, school_id: UUID) -> Settings:
    """The school's settings. Until the first change they are the usual ones, with version 0."""
    query = select(Settings).where(Settings.school_id == school_id)
    return ctx.db.scalars(query).one_or_none() or Settings(
        school_id=school_id,
        organization_id=ctx.organization.id,
        enabled=False,
        fee_head_id=None,
        students=dict(STUDENT_RULE),
        staff=dict(STAFF_RULE),
        skip_holidays=True,
        hold_days=3,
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


def school(ctx: Context, school_id: UUID, code: str, *, change: bool = False) -> list[UUID]:
    """Before an operation on the catalogue of a school. Returns the campuses reached."""
    found = campuses(ctx, school_id, code)
    if school_id not in ctx.grants.hierarchy.school_names or not found:
        raise not_found()
    enabled(ctx, school_id)
    if change:
        open_school(ctx, school_id)
    return found


def campus(ctx: Context, campus_id: UUID, code: str, *, change: bool = False) -> UUID:
    """Before an operation at a campus. Returns the school."""
    school_id = ctx.grants.hierarchy.campus_schools.get(campus_id)
    if school_id is None or not ctx.grants.allows(code, access.campus(school_id, campus_id)):
        raise not_found()
    enabled(ctx, school_id)
    if change:
        open_school(ctx, school_id)
    return school_id


def open_school(ctx: Context, school_id: UUID) -> None:
    if school_id not in ctx.grants.hierarchy.active_schools:
        raise conflict("school_suspended")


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
