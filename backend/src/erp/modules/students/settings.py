"""Settings of one school: its number pattern and the details it reports (FR-002, FR-007)."""

from typing import Any
from uuid import UUID

from sqlalchemy import select

from erp.core.errors import conflict, not_found
from erp.core.request_context import Context
from erp.modules.access import public as access
from erp.modules.audit.public import Event, changes
from erp.modules.students import rules
from erp.modules.students import schemas as s
from erp.modules.students.models import StudentSettings

FIELDS = ("number_prefix", "number_digits", "next_number", "pen", "apaar_id", "social_category")
REPORTING = ("pen", "apaar_id", "social_category")


def of(ctx: Context, school_id: UUID) -> StudentSettings:
    """The school's settings. Until the first change they are the usual ones, with version 0."""
    query = select(StudentSettings).where(StudentSettings.school_id == school_id)
    return ctx.db.scalars(query).one_or_none() or StudentSettings(
        school_id=school_id,
        organization_id=ctx.organization.id,
        number_prefix="",
        number_digits=4,
        next_number=1,
        pen=False,
        apaar_id=False,
        social_category=False,
        version=0,
    )


def reporting(ctx: Context, school_id: UUID) -> list[str]:
    """Details for government reporting that the school has turned on."""
    found = of(ctx, school_id)
    return [name for name in REPORTING if getattr(found, name)]


def require_school(ctx: Context, school_id: UUID, code: str) -> None:
    """Before changing what a whole school shares."""
    view_school(ctx, school_id, "school.view")
    access.require(ctx.grants, code, access.school(school_id))
    if school_id not in ctx.grants.hierarchy.active_schools:
        raise conflict("school_suspended")


def view_school(ctx: Context, school_id: UUID, code: str) -> None:
    known = school_id in ctx.grants.hierarchy.school_names
    if not known or not ctx.grants.holds_in_school(code, school_id):
        raise not_found()


def view(ctx: Context, school_id: UUID) -> Any:
    view_school(ctx, school_id, "student.manage")
    return of(ctx, school_id)


def update(ctx: Context, school_id: UUID, body: s.StudentSettingsUpdate) -> Any:
    require_school(ctx, school_id, "student.settings")
    row = of(ctx, school_id)
    if row.version != body.version:
        raise conflict("changed")
    values = s.given(body)
    if "number_prefix" in values:
        rules.check_prefix(values["number_prefix"])
    before = {f: getattr(row, f) for f in FIELDS}
    for key, value in values.items():
        setattr(row, key, value)
    row.version += 1
    ctx.db.add(row)
    ctx.db.flush()
    old, new = changes(before, {f: getattr(row, f) for f in FIELDS})
    if new:
        ctx.record(
            Event(
                "student_settings.updated",
                "success",
                "school",
                school_id,
                school_id,
                None,
                old,
                new,
            )
        )
    return row
