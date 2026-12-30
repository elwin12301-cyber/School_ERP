"""What a class teaches in one year."""

from uuid import uuid7

from sqlalchemy import select

from erp.core.request_context import Context
from erp.modules.academics.models import AcademicYear, SchoolBoard, SchoolClass, YearClass


def find_year_class(ctx: Context, year: AcademicYear, item: SchoolClass) -> YearClass | None:
    query = select(YearClass).where(YearClass.year_id == year.id, YearClass.class_id == item.id)
    return ctx.db.scalars(query).one_or_none()


def use_in_year(ctx: Context, year: AcademicYear, item: SchoolClass) -> YearClass:
    """The class's row for the year, created when the year first needs it."""
    row = find_year_class(ctx, year, item)
    if row is None:
        row = YearClass(
            id=uuid7(),
            organization_id=ctx.organization.id,
            school_id=year.school_id,
            year_id=year.id,
            class_id=item.id,
            class_name=item.name,
            board_name=ctx.db.scalars(
                select(SchoolBoard.name).where(SchoolBoard.id == item.board_id)
            ).one(),
            position=item.position,
            version=1,
        )
        ctx.db.add(row)
        ctx.db.flush()
    return row
