"""The only check of what a guardian may see (FR-001, FR-006, research R3).

Nothing is remembered between requests, so access that was withdrawn ends with the next request.
"""

from datetime import date, timedelta
from uuid import UUID

from sqlalchemy import select

from erp.core.errors import AppError
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.audit.public import Event
from erp.modules.portal import notices
from erp.modules.portal.models import PortalAccess
from erp.modules.students import public as students
from erp.modules.students.public import Child

AFTER_LEAVING = timedelta(days=90)


def until(last_day: date | None) -> date | None:
    """The last day on which the family of a student who left sees anything."""
    return last_day + AFTER_LEAVING if last_day else None


def ended(ctx: Context, last_day: date | None) -> bool:
    end = until(last_day)
    return end is not None and academics.today(ctx) > end


def children(ctx: Context) -> list[Child]:
    """Every child that the signed-in guardian sees now, by name."""
    row = PortalAccess
    given = {
        (guardian, student): fees
        for guardian, student, fees in ctx.db.execute(
            select(row.guardian_id, row.student_id, row.fees).where(
                row.user_id == ctx.user.id, row.status == "active"
            )
        )
    }
    return [
        Child(c.seen, c.guardian_id, c.guardian_name, given[(c.guardian_id, c.student_id)])
        for c in students.children_of(ctx, given)
        if not ended(ctx, c.last_day)
    ]


def hidden(ctx: Context, student_id: UUID, reason: str) -> AppError:
    """The same answer as for a child that does not exist. The attempt is recorded."""
    values = {"operation": ctx.operation, "reason": reason}
    event = Event("access.denied", "denied", "student", student_id, new=values)
    return AppError(404, "not_found", event=event)


def child(ctx: Context, student_id: UUID) -> Child:
    """Before every answer about a child."""
    found = next((c for c in children(ctx) if c.student_id == student_id), None)
    if found is None:
        raise hidden(ctx, student_id, "no access to the child")
    if notices.unread(ctx, {found.school_id}):
        raise AppError(403, "notice_unread")
    return found


def child_with_fees(ctx: Context, student_id: UUID) -> Child:
    found = child(ctx, student_id)
    if not found.fees:
        raise hidden(ctx, student_id, "no access to fees")
    return found
