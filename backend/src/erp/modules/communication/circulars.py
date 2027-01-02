"""Writing, approving, sending and withdrawing circulars and alerts (stories 1 and 2)."""

from datetime import datetime
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import delete, or_, select

from erp.adapters import malware, pictures, storage
from erp.core import clock, paging
from erp.core.errors import AppError, conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.audit.public import Event
from erp.modules.communication import audience, delivery, reach
from erp.modules.communication import schemas as s
from erp.modules.communication.models import Circular, CircularText, Delivery, Recipient
from erp.modules.identity import public as identity
from erp.modules.students import public as students

MAX_BYTES = 10 * 1024 * 1024
REACHED = ("waiting", "sending", "sent", "delivered")


def record(ctx: Context, row: Circular, action: str, **values: Any) -> None:
    ctx.record(
        Event(
            action,
            target_type="circular",
            target_id=row.id,
            school_id=row.school_id,
            campus_id=row.campus_id,
            new={"kind": row.kind, "to": row.audience.get("to"), "status": row.status, **values},
        )
    )


def needs_approval(row: Circular) -> bool:
    return row.kind == "circular" and row.audience.get("to") in audience.WIDE


def check_version(row: Circular, version: int) -> None:
    if row.version != version:
        raise conflict("changed")


def texts(ctx: Context, ids: list[UUID]) -> dict[UUID, list[CircularText]]:
    query = select(CircularText).where(CircularText.circular_id.in_(ids))
    found: dict[UUID, list[CircularText]] = {i: [] for i in ids}
    for row in ctx.db.scalars(query.order_by(CircularText.language)):
        found[row.circular_id].append(row)
    return found


def views(ctx: Context, rows: list[Circular]) -> list[dict[str, Any]]:
    said = texts(ctx, [r.id for r in rows])
    people = {r.written_by for r in rows} | {r.approved_by for r in rows}
    names = identity.get_users(ctx.db, {p for p in people if p})
    return [
        {
            "id": r.id,
            "kind": r.kind,
            "audience": {"ids": [], "staff_too": False, **r.audience},
            "texts": said[r.id],
            "answer_wanted": r.answer_wanted,
            "has_file": bool(r.file_key),
            "send_at": r.send_at,
            "status": r.status,
            "needs_approval": needs_approval(r),
            "written_by": names[r.written_by].full_name if r.written_by else "",
            "approved_by": names[r.approved_by].full_name if r.approved_by else None,
            "sent_at": r.sent_at,
            "reason": r.reason,
            "version": r.version,
        }
        for r in rows
    ]


def view(ctx: Context, row: Circular) -> dict[str, Any]:
    ctx.db.flush()
    ctx.db.refresh(row)
    return views(ctx, [row])[0]


def listing(ctx: Context, school_id: UUID, cursor: str | None) -> dict[str, Any]:
    reach.writer(ctx, school_id)
    query = select(Circular).where(Circular.school_id == school_id)
    if not reach.sends(ctx, school_id, None):
        campuses = [
            c
            for c, owner in ctx.grants.hierarchy.campus_schools.items()
            if owner == school_id and reach.sends(ctx, school_id, c)
        ]
        query = query.where(
            or_(Circular.written_by == ctx.user.id, Circular.campus_id.in_(campuses))
        )
    rows, cursor = paging.page(ctx.db, query, Circular.id, cursor, 20)
    return {"items": views(ctx, rows), "next_cursor": cursor}


def _aim(ctx: Context, school_id: UUID, wanted: dict[str, Any], *, alert: bool) -> audience.Target:
    aim = audience.target(ctx, school_id, wanted)
    audience.allowed(ctx, school_id, aim, alert=alert)
    return aim


def _set_texts(ctx: Context, row: Circular, given: list[s.CircularText]) -> None:
    if len({t.language for t in given}) != len(given):
        raise invalid("texts", "repeated")
    ctx.db.execute(delete(CircularText).where(CircularText.circular_id == row.id))
    for text in given:
        ctx.db.add(
            CircularText(
                organization_id=ctx.organization.id, circular_id=row.id, **text.model_dump()
            )
        )
    ctx.db.flush()


def _later(value: datetime | None) -> datetime | None:
    if value and value.tzinfo is None:
        raise invalid("send_at", "invalid")
    return value if value and value > clock.now() else None


def write(ctx: Context, school_id: UUID, body: s.CircularWrite) -> dict[str, Any]:
    reach.writer(ctx, school_id)
    reach.require_active_school(ctx, school_id)
    wanted = body.audience.model_dump(mode="json")
    aim = _aim(ctx, school_id, wanted, alert=body.kind == "alert")
    row = Circular(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=school_id,
        campus_id=aim.campus_id,
        kind=body.kind,
        audience=wanted,
        answer_wanted=body.answer_wanted,
        send_at=None if body.kind == "alert" else _later(body.send_at),
        status="draft",
        written_by=ctx.user.id,
    )
    ctx.db.add(row)
    ctx.db.flush()
    _set_texts(ctx, row, body.texts)
    record(ctx, row, "comm_circular.written")
    return view(ctx, row)


def get(ctx: Context, circular_id: UUID) -> dict[str, Any]:
    return view(ctx, reach.circular(ctx, circular_id))


def _draft(ctx: Context, circular_id: UUID) -> Circular:
    """A circular that may still change. A changed draft must be approved again."""
    row = reach.circular(ctx, circular_id, lock=True)
    reach.require_active_school(ctx, row.school_id)
    if row.status not in ("draft", "waiting"):
        raise conflict("already_sent")
    if row.written_by != ctx.user.id:
        raise not_found()
    row.status = "draft"
    return row


def change(ctx: Context, circular_id: UUID, body: s.CircularChange) -> dict[str, Any]:
    row = _draft(ctx, circular_id)
    check_version(row, body.version)
    if body.audience:
        wanted = body.audience.model_dump(mode="json")
        aim = _aim(ctx, row.school_id, wanted, alert=row.kind == "alert")
        row.audience, row.campus_id = wanted, aim.campus_id
    if body.answer_wanted is not None:
        row.answer_wanted = body.answer_wanted
    if "send_at" in body.model_fields_set and row.kind != "alert":
        row.send_at = _later(body.send_at)
    row.version += 1
    ctx.db.flush()
    if body.texts:
        _set_texts(ctx, row, body.texts)
    record(ctx, row, "comm_circular.changed")
    return view(ctx, row)


def attach(ctx: Context, circular_id: UUID, data: bytes) -> dict[str, Any]:
    row = _draft(ctx, circular_id)
    if len(data) > MAX_BYTES:
        raise invalid("file", "too_large")
    malware.scan(data)
    if data.startswith(b"%PDF-"):
        row.media_type, extension = "application/pdf", "pdf"
    else:
        data, row.media_type, extension = pictures.redraw(data, 3000, "JPEG"), "image/jpeg", "jpg"
    row.file_key = storage.save(ctx.organization.id, "circulars", extension, data)
    row.version += 1
    record(ctx, row, "comm_circular.changed")
    return view(ctx, row)


def file(ctx: Context, row: Circular) -> tuple[bytes, str, str]:
    if not row.file_key:
        raise not_found()
    data = storage.read(ctx.organization.id, row.file_key)
    return data, str(row.media_type), f"notice.{row.file_key.rsplit('.', 1)[1]}"


def download(ctx: Context, circular_id: UUID) -> tuple[bytes, str, str]:
    return file(ctx, reach.circular(ctx, circular_id))


def count(ctx: Context, school_id: UUID, body: s.Audience) -> dict[str, int]:
    """Who would be told, before anything is sent (FR-003)."""
    reach.writer(ctx, school_id)
    aim = _aim(ctx, school_id, body.model_dump(mode="json"), alert=False)
    people = audience.people(ctx, school_id, aim)
    email_on = reach.settings(ctx, school_id).email_on
    return {
        "people": len(people),
        "portal": sum(p.portal for p in people),
        "email": sum(bool(email_on and p.email) for p in people),
        "unreached": sum(not p.portal and not (email_on and p.email) for p in people),
    }


def send(ctx: Context, circular_id: UUID, version: int) -> dict[str, Any]:
    row = reach.circular(ctx, circular_id, lock=True)
    if row.status == "waiting":
        raise conflict("needs_approval")
    if row.status != "draft":
        raise conflict("already_sent")
    row = _draft(ctx, circular_id)
    check_version(row, version)
    alert = row.kind == "alert"
    aim = _aim(ctx, row.school_id, row.audience, alert=alert)
    if alert:
        ctx.require_confirmation()
    if not audience.people(ctx, row.school_id, aim):
        raise conflict("nobody_to_reach")
    if needs_approval(row):
        row.status = "waiting"
    else:
        delivery.release(ctx.db, row)
    row.version += 1
    record(ctx, row, "comm_circular.sent")
    return view(ctx, row)


def approve(ctx: Context, circular_id: UUID, version: int) -> dict[str, Any]:
    row = reach.circular(ctx, circular_id, lock=True)
    reach.require_active_school(ctx, row.school_id)
    if not reach.sends(ctx, row.school_id, row.campus_id):
        raise not_found()
    if row.status != "waiting":
        raise conflict("already_sent")
    check_version(row, version)
    if row.written_by == ctx.user.id:
        raise AppError(403, "own_request")
    _aim(ctx, row.school_id, row.audience, alert=False)
    row.approved_by = ctx.user.id
    delivery.release(ctx.db, row)
    row.version += 1
    record(ctx, row, "comm_circular.approved")
    return view(ctx, row)


def withdraw(ctx: Context, circular_id: UUID, version: int, reason: str) -> dict[str, Any]:
    row = reach.circular(ctx, circular_id, lock=True)
    if row.status == "withdrawn":
        raise conflict("already_sent")
    check_version(row, version)
    row.status, row.reason, row.withdrawn_by = "withdrawn", reason, ctx.user.id
    row.version += 1
    record(ctx, row, "comm_circular.withdrawn", reason=reason)
    return view(ctx, row)


def reached(ctx: Context, circular_id: UUID, cursor: str | None, unreached: bool) -> dict[str, Any]:
    """Who was told, by which way, and with what result (FR-013)."""
    row = reach.circular(ctx, circular_id)
    query = select(Recipient).where(Recipient.circular_id == row.id)
    if unreached:
        got = select(Delivery.recipient_id).where(Delivery.status.in_(REACHED))
        query = query.where(~Recipient.portal, Recipient.id.not_in(got))
    rows, cursor = paging.page(ctx.db, query, Recipient.id, cursor, 50)
    sent: dict[UUID, list[Delivery]] = {r.id: [] for r in rows}
    found = select(Delivery).where(Delivery.recipient_id.in_(sent)).order_by(Delivery.way)
    for item in ctx.db.scalars(found):
        sent[item.recipient_id].append(item)
    guardians = students.guardian_names(ctx, {r.guardian_id for r in rows if r.guardian_id})
    users = identity.get_users(ctx.db, {r.user_id for r in rows if r.user_id})
    items = []
    for person in rows:
        name, phone = "", None
        if person.guardian_id:
            name, phone = guardians.get(person.guardian_id, ("", None))
        elif person.user_id:
            name = users[person.user_id].full_name
        items.append(
            {
                "recipient_id": person.id,
                "name": name,
                "phone": phone,
                "seen": person.seen_at is not None,
                "answer": person.answer,
                "unreached": not person.portal
                and not any(d.status in REACHED for d in sent[person.id]),
                "deliveries": sent[person.id],
            }
        )
    return {"items": items, "next_cursor": cursor}
