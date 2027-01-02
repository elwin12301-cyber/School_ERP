"""What other modules may use from the parent portal."""

from collections.abc import Collection
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select

from erp.core.request_context import Context
from erp.modules.portal import notices, reach
from erp.modules.portal.models import PortalAccess
from erp.modules.students.public import Child

__all__ = ["Account", "accounts", "children"]


@dataclass(frozen=True)
class Account:
    user_id: UUID
    fees: bool


def accounts(ctx: Context, guardian_ids: Collection[UUID]) -> dict[tuple[UUID, UUID], Account]:
    """Access that is active now. Keys are guardian and student."""
    row = PortalAccess
    query = select(row.guardian_id, row.student_id, row.user_id, row.fees).where(
        row.guardian_id.in_(guardian_ids), row.status == "active"
    )
    return {(g, s): Account(u, f) for g, s, u, f in ctx.db.execute(query)}


def children(ctx: Context) -> list[Child]:
    """The children of the signed-in guardian about whom they may be told now."""
    return [c for c in reach.children(ctx) if not notices.unread(ctx, {c.school_id})]
