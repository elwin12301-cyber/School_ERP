"""Digital items and the report (story 5)."""

from datetime import date
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import func, select

from erp.adapters import malware, pictures, storage
from erp.core import clock
from erp.core.errors import invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.library import reach
from erp.modules.library import schemas as s
from erp.modules.library.catalogue import _decoded
from erp.modules.library.models import Charge, Copy, Digital, Loan, Title

MAX_BYTES = 5 * 1024 * 1024


def item_shown(row: Digital) -> dict[str, Any]:
    names = ("id", "name", "subject", "link", "staff", "families")
    return {**{n: getattr(row, n) for n in names}, "file": row.file_key is not None}


def of_school(ctx: Context, school_id: UUID) -> list[Digital]:
    query = select(Digital).where(Digital.school_id == school_id, Digital.removed_at.is_(None))
    return list(ctx.db.scalars(query.order_by(Digital.subject, Digital.name)))


def listed(ctx: Context, school_id: UUID) -> dict[str, Any]:
    reach.school(ctx, school_id, reach.MANAGE)
    return {"items": [item_shown(r) for r in of_school(ctx, school_id)]}


def add(ctx: Context, school_id: UUID, body: s.LibraryDigitalSave) -> dict[str, Any]:
    reach.school(ctx, school_id, reach.MANAGE, change=True)
    if not body.may_share:
        raise invalid("may_share", "required")
    if not (body.staff or body.families):
        raise invalid("staff", "audience")
    if (body.link is None) == (body.file_base64 is None):
        raise invalid("link", "file_or_link")
    row = Digital(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=school_id,
        name=body.name,
        subject=body.subject,
        link=body.link,
        staff=body.staff,
        families=body.families,
        confirmed_by=ctx.user.id,
    )
    if body.file_base64 is not None:
        data = _decoded(body.file_base64)
        if not data or len(data) > MAX_BYTES:
            raise invalid("file_base64", "too_large" if data else "required")
        malware.scan(data)
        if data.startswith(b"%PDF-"):
            row.media_type, extension = "application/pdf", "pdf"
        else:
            data, row.media_type, extension = (
                pictures.redraw(data, 3000, "JPEG"),
                "image/jpeg",
                "jpg",
            )
        row.file_key = storage.save(ctx.organization.id, "library", extension, data)
    ctx.db.add(row)
    ctx.db.flush()
    reach.record(ctx, "library_digital.saved", school_id, name=row.name)
    return item_shown(row)


def remove(ctx: Context, item_id: UUID) -> None:
    row = ctx.db.get(Digital, item_id)
    if row is None or row.removed_at is not None:
        raise not_found()
    reach.school(ctx, row.school_id, reach.MANAGE, change=True)
    row.removed_at = clock.now()
    ctx.db.flush()
    reach.record(ctx, "library_digital.removed", row.school_id, name=row.name)


def file_of(
    ctx: Context, item_id: UUID, school_ids: set[UUID], audience: str
) -> tuple[bytes, str, str]:
    """The caller has found out which schools the person belongs to."""
    row = ctx.db.get(Digital, item_id)
    if (
        row is None
        or row.removed_at is not None
        or row.school_id not in school_ids
        or not getattr(row, audience)
        or row.file_key is None
    ):
        raise not_found()
    data = storage.read(ctx.organization.id, row.file_key)
    return data, str(row.media_type), f"item.{row.file_key.rsplit('.', 1)[1]}"


def report(ctx: Context, campus_id: UUID, first: date, last: date) -> dict[str, Any]:
    """Figures and titles; never who borrowed."""
    reach.campus(ctx, campus_id, reach.VIEW)
    here = Loan.campus_id == campus_id
    within = Loan.lent_on.between(first, last)

    def count(*conditions: Any) -> int:
        return ctx.db.scalar(select(func.count()).select_from(Loan).where(here, *conditions)) or 0

    def top(column: Any) -> list[dict[str, Any]]:
        query = (
            select(column, func.count())
            .select_from(Loan)
            .join(Copy, Copy.id == Loan.copy_id)
            .join(Title, Title.id == Copy.title_id)
            .where(here, within)
            .group_by(column)
            .order_by(func.count().desc(), column)
            .limit(10)
        )
        return [{"name": name, "count": n} for name, n in ctx.db.execute(query)]

    charged = select(func.coalesce(func.sum(Charge.amount), 0)).where(
        Charge.campus_id == campus_id, Charge.on.between(first, last), Charge.state != "waived"
    )
    today = academics.today(ctx)
    return {
        "lent": count(within),
        "returned": count(Loan.returned_on.between(first, last), Loan.ended_as == "returned"),
        "out": count(Loan.returned_on.is_(None)),
        "overdue": count(Loan.returned_on.is_(None), Loan.due_on < today),
        "fines_charged": int(ctx.db.scalar(charged) or 0),
        "popular": top(Title.name),
        "subjects": top(Title.subject),
    }
