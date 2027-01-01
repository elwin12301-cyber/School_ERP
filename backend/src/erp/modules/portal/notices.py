"""The school's privacy notice for guardians (FR-034, research R16).

Showing it is recorded. It is not consent, and nothing here says so.
"""

from collections.abc import Collection
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import and_, func, select
from sqlalchemy.dialects.postgresql import insert

from erp.core import clock
from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.access import public as access
from erp.modules.audit.public import Event
from erp.modules.portal import schemas as s
from erp.modules.portal.models import NoticeReading, PortalNotice


def newest(ctx: Context, school_ids: Collection[UUID]) -> dict[UUID, PortalNotice]:
    row = PortalNotice
    latest = (
        select(row.school_id, func.max(row.number).label("number"))
        .where(row.school_id.in_(school_ids))
        .group_by(row.school_id)
        .subquery()
    )
    query = select(row).join(
        latest, and_(latest.c.school_id == row.school_id, latest.c.number == row.number)
    )
    return {n.school_id: n for n in ctx.db.scalars(query)}


def described(school_id: UUID, row: PortalNotice | None) -> dict[str, Any]:
    return {
        "school_id": school_id,
        "number": row.number if row else 0,
        "text": row.text if row else "",
        "written_at": row.at if row else None,
    }


def require_school(ctx: Context, school_id: UUID) -> None:
    known = school_id in ctx.grants.hierarchy.school_names
    if not known or not ctx.grants.holds_in_school("portal.view", school_id):
        raise not_found()


def view(ctx: Context, school_id: UUID) -> Any:
    require_school(ctx, school_id)
    return described(school_id, newest(ctx, [school_id]).get(school_id))


def save(ctx: Context, school_id: UUID, body: s.PortalNoticeSave) -> Any:
    require_school(ctx, school_id)
    access.require(ctx.grants, "portal.manage", access.school(school_id))
    if school_id not in ctx.grants.hierarchy.active_schools:
        raise conflict("school_suspended")
    earlier = newest(ctx, [school_id]).get(school_id)
    if (earlier.number if earlier else 0) != body.number:
        raise conflict("changed")
    if earlier and earlier.text == body.text:
        return described(school_id, earlier)  # nobody needs to read the same again
    row = PortalNotice(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=school_id,
        number=body.number + 1,
        text=body.text,
        written_by=ctx.user.id,
        at=clock.now(),
    )
    ctx.db.add(row)
    ctx.db.flush()
    new = {"number": row.number}
    event = Event("portal_notice.written", "success", "school", school_id, school_id, new=new)
    ctx.record(event)
    return described(school_id, row)


def unread(ctx: Context, school_ids: Collection[UUID]) -> list[PortalNotice]:
    """Notices that the signed-in guardian was not shown yet."""
    shown = newest(ctx, school_ids)
    query = select(NoticeReading.notice_id).where(
        NoticeReading.user_id == ctx.user.id,
        NoticeReading.notice_id.in_([n.id for n in shown.values()]),
    )
    read = set(ctx.db.scalars(query))
    return [n for n in shown.values() if n.id not in read]


def record_reading(ctx: Context, school_ids: Collection[UUID], body: s.NoticeReading) -> None:
    row = newest(ctx, school_ids).get(body.school_id)
    if row is None:
        raise not_found()
    if row.number != body.number:
        raise invalid("number", "changed")  # a newer one was written meanwhile
    values = {"organization_id": ctx.organization.id, "notice_id": row.id, "user_id": ctx.user.id}
    added = insert(NoticeReading).values(**values).on_conflict_do_nothing()
    if ctx.db.scalar(added.returning(NoticeReading.notice_id)):
        new = {"number": row.number}
        event = Event(
            "portal_notice.shown", "success", "school", row.school_id, row.school_id, new=new
        )
        ctx.record(event)
