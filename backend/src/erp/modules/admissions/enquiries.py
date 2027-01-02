"""Who asked about admission, and who calls them back (Story 8, FR-032 and FR-033)."""

from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import select

from erp.core import clock, paging
from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.access import public as access
from erp.modules.admissions import applying, forms, reach, rounds
from erp.modules.admissions import schemas as s
from erp.modules.admissions.models import Enquiry
from erp.modules.audit.public import Event
from erp.modules.identity import public as identity
from erp.modules.organizations import public as organizations
from erp.modules.students import public as students

OUT = (
    "id", "contact_name", "phone", "child_name", "class_id", "source", "notes", "responsible_id",
    "next_on", "status", "reason", "application_id", "version",
)  # fmt: skip


def _record(ctx: Context, action: str, row: Enquiry, **new: Any) -> None:
    """Never a name or a number (research R9)."""
    ctx.record(
        Event(
            action, "success", "enquiry", row.id, row.school_id,
            new={"status": row.status, **new},
        )
    )  # fmt: skip


def _out(ctx: Context, rows: list[Enquiry]) -> list[dict[str, Any]]:
    people = identity.get_users(ctx.db, {r.responsible_id for r in rows if r.responsible_id})
    return [
        {f: getattr(r, f) for f in OUT}
        | {
            "contact_name": r.contact_name or "",
            "phone": r.phone or "",
            "responsible_name": people[r.responsible_id].full_name if r.responsible_id else None,
        }
        for r in rows
    ]


def _values(ctx: Context, school_id: UUID, body: Any) -> dict[str, Any]:
    """What was typed, checked."""
    number = students.phone(body.phone)
    if number is None:
        raise invalid("phone", "invalid_phone")
    if body.class_id and body.class_id not in academics.class_names(ctx, school_id, active=True):
        raise invalid("class_id", "unknown")
    return {
        "contact_name": body.contact_name,
        "phone": number,
        "child_name": body.child_name,
        "class_id": body.class_id,
    }


def _responsible(ctx: Context, user_id: UUID | None) -> UUID | None:
    if user_id and user_id not in identity.active_ids(ctx.db, [user_id]):
        raise invalid("responsible_id", "unknown")
    return user_id


def listing(
    ctx: Context, school_id: UUID, status: str | None, due: bool, cursor: str | None
) -> dict[str, Any]:
    reach.view(ctx, school_id)
    query = select(Enquiry).where(Enquiry.school_id == school_id)
    if due:
        query = query.where(Enquiry.status == "open", Enquiry.next_on <= forms.today(ctx))
    elif status:
        query = query.where(Enquiry.status == status)
    rows, following = paging.page(ctx.db, query, Enquiry.id, cursor, 50)
    return {"items": _out(ctx, rows), "next_cursor": following}


def _may_change(ctx: Context, school_id: UUID) -> None:
    """An enquiry belongs to the school, so whoever handles a campus of it may work on it."""
    reach.view(ctx, school_id)
    if not ctx.grants.holds_in_school("admission.handle", school_id):
        raise access.denied("admission.handle", access.school(school_id))
    reach.require_active_school(ctx, school_id)


def add(ctx: Context, school_id: UUID, body: s.EnquiryCreate) -> dict[str, Any]:
    _may_change(ctx, school_id)
    row = Enquiry(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=school_id,
        source=body.source,
        notes=body.notes,
        next_on=body.next_on,
        responsible_id=_responsible(ctx, body.responsible_id),
        **_values(ctx, school_id, body),
    )
    ctx.db.add(row)
    ctx.db.flush()
    _record(ctx, "enquiry.created", row, kind=row.source)
    [result] = _out(ctx, [row])
    return result


def update(ctx: Context, enquiry_id: UUID, body: s.EnquiryUpdate) -> dict[str, Any]:
    query = select(Enquiry).where(Enquiry.id == enquiry_id).with_for_update()
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    _may_change(ctx, row.school_id)
    if row.status == "applied":
        raise conflict("status_conflict")
    rounds.check_version(row, body.version)
    sent = body.model_fields_set
    if "notes" in sent:
        row.notes = body.notes
    if "next_on" in sent:
        row.next_on = body.next_on
    if "responsible_id" in sent:
        row.responsible_id = _responsible(ctx, body.responsible_id)
    if body.status == "closed":
        if not body.reason:
            raise invalid("reason", "required")
        row.status, row.reason, row.closed_at = "closed", body.reason, clock.now()
    elif body.status == "open":
        row.status, row.reason, row.closed_at = "open", None, None
    ctx.db.flush()
    _record(ctx, "enquiry.updated", row, reason=body.reason)
    [result] = _out(ctx, [row])
    return result


def send(ctx: Context, school_id: UUID, body: s.PublicEnquiry) -> None:
    """The short public form. The answer says nothing about what the school already knows."""
    found = reach.settings(ctx, school_id)
    active = organizations.hierarchy(ctx.db).active_schools
    if not found.enabled or not found.enquiry_form or school_id not in active:
        raise not_found()
    applying.limit(ctx, "enquiry", school_id)
    notice = rounds.latest_notice(ctx, school_id)
    if notice is None or body.notice_number != notice.number:
        raise conflict("changed")
    row = Enquiry(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=school_id,
        source="website",
        next_on=forms.today(ctx),  # somebody has to call
        **_values(ctx, school_id, body),
    )
    ctx.db.add(row)
    ctx.db.flush()
    _record(ctx, "enquiry.created", row, kind=row.source)
