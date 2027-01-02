"""What other modules may use from staff records."""

from collections.abc import Collection
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import func, select

from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.hr.models import Staff


@dataclass(frozen=True)
class Member:
    staff_id: UUID
    name: str
    user_id: UUID | None
    campus_id: UUID


def working(ctx: Context, school_id: UUID, campus_ids: Collection[UUID]) -> list[Member]:
    """Staff who have not left, by name. Names and accounts only; the caller checks who may ask."""
    row = Staff
    query = (
        select(row.id, row.full_name, row.user_id, row.campus_id)
        .where(row.school_id == school_id, row.campus_id.in_(campus_ids), row.left_on.is_(None))
        .order_by(row.search_name)
    )
    return [Member(*found) for found in ctx.db.execute(query)]


@dataclass(frozen=True)
class Reader:
    """A member of staff as the library knows a borrower."""

    staff_id: UUID
    name: str
    number: str
    campus_id: UUID
    user_id: UUID | None
    email: str | None
    left: bool


def readers(
    ctx: Context,
    school_id: UUID,
    *,
    ids: Collection[UUID] | None = None,
    campus_id: UUID | None = None,
    text: str | None = None,
    user_id: UUID | None = None,
) -> list[Reader]:
    """Staff as borrowers, those who left included. The caller checks who may ask."""
    if ids is not None and not ids:
        return []
    row = Staff
    query = select(
        row.id, row.full_name, row.employee_number, row.campus_id, row.user_id, row.email,
        row.left_on,
    ).where(row.school_id == school_id)  # fmt: skip
    if ids is not None:
        query = query.where(row.id.in_(ids))
    if campus_id is not None:
        query = query.where(row.campus_id == campus_id)
    if user_id is not None:
        query = query.where(row.user_id == user_id)
    if text is not None:
        number = func.lower(row.employee_number) == text.strip().lower()
        query = query.where(
            row.search_name.contains(text.strip().lower(), autoescape=True) | number
        ).limit(30)
    today = academics.today(ctx)
    return [
        Reader(r.id, r.full_name, r.employee_number, r.campus_id, r.user_id, r.email,
               r.left_on is not None and r.left_on < today)
        for r in ctx.db.execute(query)
    ]  # fmt: skip


def schools_of(ctx: Context, user_id: UUID) -> list[tuple[UUID, UUID]]:
    """School and staff record of a signed-in person."""
    query = select(Staff.school_id, Staff.id).where(Staff.user_id == user_id)
    return [(school, staff) for school, staff in ctx.db.execute(query)]
