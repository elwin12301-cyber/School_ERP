"""Who may see and change academic setup, and when a year may change.

A year, its classes and subjects are shared by a school's campuses. Sections and teacher assignments
belong to one campus. Anything outside a person's view looks as if it did not exist.
"""

from datetime import date
from typing import Protocol
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import select, text

from erp.core import clock
from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import rules
from erp.modules.academics.models import AcademicYear, SchoolClass, Section, YearClass
from erp.modules.access import public as access


class HasVersion(Protocol):
    version: int


def today(ctx: Context) -> date:
    return clock.now().astimezone(ZoneInfo(ctx.organization.time_zone)).date()


def check_version(row: HasVersion, version: int) -> None:
    """Refuse a save that started from an older copy (research R4)."""
    if row.version != version:
        raise conflict("changed")
    row.version += 1


def view_school(ctx: Context, school_id: UUID) -> None:
    known = school_id in ctx.grants.hierarchy.school_names
    if not known or not ctx.grants.holds_in_school("academic.view", school_id):
        raise not_found()


def require_active_school(ctx: Context, school_id: UUID) -> None:
    if school_id not in ctx.grants.hierarchy.active_schools:
        raise conflict("school_suspended")


def lock(ctx: Context, school_id: UUID, *, shared: bool = False) -> None:
    """One academic change at a time in a school, until the transaction ends.

    Without it, a change could be saved in a year that closes at the same moment, or a renamed class
    could miss a year being created.

    Work that only needs the setup to stay as it is takes a shared lock. Any number of people can
    hold it together, but no academic change happens meanwhile.
    """
    kind = "pg_advisory_xact_lock_shared" if shared else "pg_advisory_xact_lock"
    ctx.db.execute(
        text(f"SELECT {kind}(hashtextextended(:k, 0))"),
        {"k": f"academics:{school_id}"},
    )
    ctx.db.expire_all()  # read again whatever was read before waiting


def change_school(ctx: Context, school_id: UUID, code: str = "academic.manage") -> None:
    """Before any change to what the whole school shares."""
    view_school(ctx, school_id)
    access.require(ctx.grants, code, access.school(school_id))
    require_active_school(ctx, school_id)
    lock(ctx, school_id)


def view_year(ctx: Context, year_id: UUID) -> AcademicYear:
    year = ctx.db.scalars(select(AcademicYear).where(AcademicYear.id == year_id)).one_or_none()
    if year is None:
        raise not_found()
    view_school(ctx, year.school_id)
    return year


def change_year(ctx: Context, year_id: UUID, change: str = "edit") -> AcademicYear:
    year = view_year(ctx, year_id)
    change_school(ctx, year.school_id)
    year = view_year(ctx, year_id)
    rules.check_status(change, year.status)
    return year


def covers_campus(ctx: Context, code: str, school_id: UUID, campus_id: UUID) -> bool:
    return ctx.grants.allows(code, access.campus(school_id, campus_id))


def view_section(
    ctx: Context, section_id: UUID, code: str = "academic.view"
) -> tuple[Section, YearClass, AcademicYear]:
    row = ctx.db.execute(
        select(Section, YearClass, AcademicYear)
        .join(YearClass, YearClass.id == Section.year_class_id)
        .join(AcademicYear, AcademicYear.id == YearClass.year_id)
        .where(Section.id == section_id)
    ).one_or_none()
    if row is None or not covers_campus(ctx, code, row[0].school_id, row[0].campus_id):
        raise not_found()
    return row[0], row[1], row[2]


def change_campus(
    ctx: Context, year: AcademicYear, campus_id: UUID, code: str
) -> tuple[AcademicYear, access.Scope]:
    """Before any change to one campus's part of a year."""
    scope = access.campus(year.school_id, campus_id)
    access.require(ctx.grants, code, scope)
    require_active_school(ctx, year.school_id)
    if campus_id not in ctx.grants.hierarchy.active_campuses:
        raise conflict("status_conflict")
    lock(ctx, year.school_id)
    year = view_year(ctx, year.id)
    rules.check_status("edit", year.status)
    return year, scope


def change_section(
    ctx: Context, section_id: UUID, code: str
) -> tuple[Section, YearClass, AcademicYear]:
    section, _, year = view_section(ctx, section_id)
    change_campus(ctx, year, section.campus_id, code)
    return view_section(ctx, section_id)


def school_class(ctx: Context, school_id: UUID, class_id: UUID) -> SchoolClass:
    """A class named in the address of a request."""
    query = select(SchoolClass).where(
        SchoolClass.id == class_id, SchoolClass.school_id == school_id
    )
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    return row


def chosen_class(ctx: Context, school_id: UUID, class_id: UUID, field: str) -> SchoolClass:
    """A class named inside a request, for new use."""
    query = select(SchoolClass).where(
        SchoolClass.id == class_id,
        SchoolClass.school_id == school_id,
        SchoolClass.status == "active",
    )
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise invalid(field, "unknown")
    return row
