"""What other modules may use from staff records."""

from collections.abc import Collection
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select

from erp.core.request_context import Context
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
