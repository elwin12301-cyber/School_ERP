"""Details for government reporting and notes on contact limits (FR-007, FR-019).

Kept in a table of their own, so that no ordinary query loads them. Every viewing is recorded.
"""

from collections.abc import Collection
from typing import Any
from uuid import UUID

from sqlalchemy import select

from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.access import public as access
from erp.modules.audit.public import changes
from erp.modules.students import schemas as s
from erp.modules.students import settings, visibility
from erp.modules.students.models import RestrictedDetails
from erp.modules.students.visibility import Seen


def _require(ctx: Context, seen: Seen) -> None:
    access.require(ctx.grants, "student.view_restricted", seen.scope)
    if not seen.latest:
        raise not_found()


def of(ctx: Context, student_ids: Collection[UUID]) -> dict[UUID, RestrictedDetails]:
    query = select(RestrictedDetails).where(RestrictedDetails.student_id.in_(student_ids))
    return {row.student_id: row for row in ctx.db.scalars(query)}


def _described(row: RestrictedDetails | None, offered: list[str]) -> dict[str, Any]:
    """A detail that the school has turned off is hidden, though it stays recorded."""
    return {
        "contact_note": row.contact_note if row else None,
        **{f: getattr(row, f) if row and f in offered else None for f in settings.REPORTING},
        "offered": offered,
        "version": row.version if row else 0,
    }


def view(ctx: Context, student_id: UUID) -> Any:
    seen = visibility.see(ctx, student_id)
    _require(ctx, seen)
    offered = settings.reporting(ctx, seen.admission.school_id)
    visibility.record(
        ctx, seen, "student.restricted_viewed", new={"details": ["contact_note", *offered]}
    )
    return _described(of(ctx, [student_id]).get(student_id), offered)


def update(ctx: Context, student_id: UUID, body: s.RestrictedUpdate) -> Any:
    seen = visibility.change(ctx, student_id, "student.manage")
    _require(ctx, seen)
    offered = settings.reporting(ctx, seen.admission.school_id)
    values = body.model_dump(exclude_unset=True, exclude={"version"})
    for name in settings.REPORTING:
        if values.get(name) and name not in offered:
            raise invalid(name, "not_offered")
        if name not in offered:
            values.pop(name, None)
    row = of(ctx, [student_id]).get(student_id)
    if (row.version if row else 0) != body.version:
        raise conflict("changed")
    if row is None:
        row = RestrictedDetails(
            student_id=student_id, organization_id=ctx.organization.id, version=0
        )
        ctx.db.add(row)
    fields = ("contact_note", *settings.REPORTING)
    before = {f: getattr(row, f) for f in fields}
    for key, value in values.items():
        setattr(row, key, value)
    row.version += 1
    ctx.db.flush()
    old, new = changes(before, {f: getattr(row, f) for f in fields})
    if new:
        visibility.record(ctx, seen, "student.restricted_updated", old=old, new=new)
    return _described(row, offered)
