"""Who may see and change staff of a school.

Whatever is outside a person's view, and everything of a school that has not turned the feature on,
looks as if it did not exist (contracts/permissions.md). A person's own record is found through the
session and needs no permission.
"""

from uuid import UUID

from sqlalchemy import select, text

from erp.core.errors import conflict, not_found
from erp.core.request_context import Context
from erp.modules.access import public as access
from erp.modules.hr.models import Staff, StaffSettings


def settings(ctx: Context, school_id: UUID) -> StaffSettings:
    """The school's settings. Until the first change they are the usual ones, with version 0."""
    query = select(StaffSettings).where(StaffSettings.school_id == school_id)
    return ctx.db.scalars(query).one_or_none() or StaffSettings(
        school_id=school_id,
        organization_id=ctx.organization.id,
        enabled=False,
        leave_year_month=4,
        number_prefix="EMP",
        next_number=1,
        teaching_offs=[7],
        other_offs=[7],
        day_basis="month",
        version=0,
    )


def view_school(ctx: Context, school_id: UUID, code: str = "hr.view") -> None:
    """For the settings themselves, which are reached before the feature is on."""
    known = school_id in ctx.grants.hierarchy.school_names
    if not known or not ctx.grants.holds_in_school(code, school_id):
        raise not_found()


def enabled(ctx: Context, school_id: UUID) -> StaffSettings:
    found = settings(ctx, school_id)
    if not found.enabled:
        raise not_found()
    return found


def view(ctx: Context, school_id: UUID, code: str = "hr.view") -> StaffSettings:
    view_school(ctx, school_id, code)
    return enabled(ctx, school_id)


def require_active_school(ctx: Context, school_id: UUID) -> None:
    if school_id not in ctx.grants.hierarchy.active_schools:
        raise conflict("school_suspended")


def change_school(ctx: Context, school_id: UUID, code: str) -> None:
    """Before a change to what the whole school shares."""
    view_school(ctx, school_id, code)
    access.require(ctx.grants, code, access.school(school_id))
    require_active_school(ctx, school_id)


def campuses(ctx: Context, school_id: UUID, code: str) -> list[UUID]:
    """The campuses of the school whose staff this permission covers."""
    return [
        campus_id
        for campus_id, owner in ctx.grants.hierarchy.campus_schools.items()
        if owner == school_id and ctx.grants.allows(code, access.campus(school_id, campus_id))
    ]


def change_campus(ctx: Context, school_id: UUID, campus_id: UUID, code: str) -> None:
    if ctx.grants.hierarchy.campus_schools.get(campus_id) != school_id:
        raise not_found()
    access.require(ctx.grants, code, access.campus(school_id, campus_id))
    require_active_school(ctx, school_id)
    if campus_id not in ctx.grants.hierarchy.active_campuses:
        raise conflict("status_conflict")


def person(ctx: Context, staff_id: UUID, code: str = "hr.view") -> Staff:
    """A staff record this permission covers."""
    row = ctx.db.get(Staff, staff_id)
    if row is None or not ctx.grants.allows(code, access.campus(row.school_id, row.campus_id)):
        raise not_found()
    enabled(ctx, row.school_id)
    return row


def own(ctx: Context) -> Staff:
    """The signed-in person's own record."""
    query = select(Staff).where(Staff.user_id == ctx.user.id)
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    enabled(ctx, row.school_id)
    return row


def lock(ctx: Context, school_id: UUID) -> None:
    """One change of numbers, balances or a month at a time in a school, until the end."""
    ctx.db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"),
        {"k": f"hr:{school_id}"},
    )
    ctx.db.expire_all()  # read again whatever was read before waiting
