"""What other modules may use from the library. Nothing here checks who may ask."""

from dataclasses import dataclass
from datetime import date
from uuid import UUID

from erp.core.request_context import Context
from erp.modules.hr import public as hr
from erp.modules.library import reach
from erp.modules.library.models import Loan, Reservation

__all__ = ["Notice", "notice"]


@dataclass(frozen=True)
class Notice:
    """Who a message about a book is for. The book is never named (research R8)."""

    school_id: UUID
    student_id: UUID | None
    staff_id: UUID | None
    on: date
    user_id: UUID | None = None  # of the member of staff
    name: str = ""
    email: str | None = None


def notice(ctx: Context, event: str, source: UUID) -> Notice | None:
    """None once it is no longer so, or if the school turned the library off."""
    row: Loan | Reservation | None
    if event == "book_ready":
        row = ctx.db.get(Reservation, source)
        on = row.held_until if row and row.state == "ready" else None
    else:
        row = ctx.db.get(Loan, source)
        on = row.due_on if row and row.returned_on is None else None
    if row is None or on is None or not reach.settings(ctx, row.school_id).enabled:
        return None
    if row.student_id:
        return Notice(row.school_id, row.student_id, None, on)
    found = hr.readers(ctx, row.school_id, ids=[row.staff_id] if row.staff_id else [])
    if not found or found[0].left:
        return None
    who = found[0]
    return Notice(row.school_id, None, row.staff_id, on, who.user_id, who.name, who.email)
