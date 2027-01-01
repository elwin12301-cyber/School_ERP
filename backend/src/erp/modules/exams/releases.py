"""From when families see published results (feature 007, FR-010, research R4).

A publication without a time is seen at once. Once families can see it, nothing hides it again.
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select

from erp.core import clock
from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.access import public as access
from erp.modules.audit.public import Event
from erp.modules.exams import reach
from erp.modules.exams import schemas as s
from erp.modules.exams.models import Publication, ResultRelease


def require_later(at: datetime) -> None:
    if at.tzinfo is None:
        raise invalid("release_at", "invalid")
    if at <= clock.now():
        raise invalid("release_at", "in_past")


def add(ctx: Context, publication: Publication, at: datetime) -> None:
    ctx.db.add(
        ResultRelease(
            organization_id=ctx.organization.id,
            publication_id=publication.id,
            release_at=at,
            set_by=ctx.user.id,
            version=1,
        )
    )
    ctx.db.flush()


def _find(ctx: Context, publication_id: UUID) -> tuple[Publication, academics.SectionInfo]:
    query = select(Publication).where(Publication.id == publication_id)
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    return row, reach.results_section(ctx, row.section_id)[0]


def _release(ctx: Context, publication_id: UUID) -> ResultRelease | None:
    query = select(ResultRelease).where(ResultRelease.publication_id == publication_id)
    return ctx.db.scalars(query.execution_options(populate_existing=True)).one_or_none()


def _described(publication_id: UUID, row: ResultRelease | None) -> dict[str, Any]:
    return {
        "publication_id": publication_id,
        "release_at": row.release_at if row else None,
        "version": row.version if row else 0,
    }


def view(ctx: Context, publication_id: UUID) -> Any:
    _find(ctx, publication_id)
    return _described(publication_id, _release(ctx, publication_id))


def save(ctx: Context, publication_id: UUID, body: s.ReleaseSave) -> Any:
    found, section = _find(ctx, publication_id)
    for code in ("result.publish", "result.view_all"):
        access.require(ctx.grants, code, access.campus(section.school_id, section.campus_id))
    if section.school_id not in ctx.grants.hierarchy.active_schools:
        raise conflict("school_suspended")
    academics.lock(ctx, section.school_id)
    row = _release(ctx, publication_id)
    if row is None or row.release_at is None or row.release_at <= clock.now():
        raise conflict("release_passed")
    if row.version != body.version:
        raise conflict("changed")
    if body.release_at:
        require_later(body.release_at)
    old = {"release_at": row.release_at.isoformat()}
    row.release_at, row.set_by = body.release_at, ctx.user.id
    row.version += 1
    ctx.db.flush()
    new = {
        "period": found.period_name,
        "class": section.class_name,
        "section": section.name,
        "release_at": body.release_at.isoformat() if body.release_at else None,
    }
    ctx.record(
        Event(
            "result.release_changed",
            "success",
            "section",
            section.id,
            section.school_id,
            section.campus_id,
            old=old,
            new=new,
        )
    )
    return _described(publication_id, row)
