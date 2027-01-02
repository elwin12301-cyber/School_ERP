"""One record for each person who works at a school, corrections to it and its documents."""

import unicodedata
from datetime import date
from typing import Any
from uuid import UUID, uuid7
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select

from erp.adapters import malware, pictures, storage
from erp.core import clock, paging
from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.access import public as access
from erp.modules.audit.public import Event
from erp.modules.hr import reach
from erp.modules.hr import schemas as s
from erp.modules.hr.models import Staff, StaffCorrection, StaffDocument
from erp.modules.hr.settings import check_version
from erp.modules.identity import public as identity

MAX_BYTES = 10 * 1024 * 1024
MAX_DOCUMENTS = 30
MAX_WAITING = 10
# Fields that a change may empty. The others are left as they are when sent as null.
MAY_BE_EMPTY = frozenset(
    {
        "user_id",
        "email",
        "address",
        "emergency_name",
        "emergency_phone",
        "department",
        "qualifications",
        "earlier_work",
        "weekly_offs",
    }
)


def today(ctx: Context) -> date:
    return clock.now().astimezone(ZoneInfo(ctx.organization.time_zone)).date()


def search_form(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def record(ctx: Context, row: Staff, action: str, **values: Any) -> None:
    ctx.record(
        Event(
            action, "success", "staff", row.id, row.school_id,
            new={"number": row.employee_number, **values},
        )
    )  # fmt: skip


def _accounts(ctx: Context, school_id: UUID) -> dict[UUID, identity.UserInfo]:
    """Working accounts of people who have a role that reaches this school."""
    ids: set[UUID] = set()
    for campus_id, owner in ctx.grants.hierarchy.campus_schools.items():
        if owner == school_id:
            ids |= access.user_ids_covering_campus(ctx.db, school_id, campus_id)
    return {u.id: u for u in identity.active_staff(ctx.db, ids)}


def _account(ctx: Context, school_id: UUID, user_id: UUID) -> identity.UserInfo:
    found = _accounts(ctx, school_id).get(user_id)
    if found is None:
        raise invalid("user_id", "unknown")
    if ctx.db.scalars(select(Staff.id).where(Staff.user_id == user_id)).first():
        raise conflict("already_assigned")
    return found


def accounts(ctx: Context, school_id: UUID, q: str | None) -> s.Accounts:
    reach.view(ctx, school_id, "hr.manage")
    taken = set(ctx.db.scalars(select(Staff.user_id).where(Staff.user_id.is_not(None))))
    wanted = search_form(q or "")
    items = [
        s.Account(user_id=u.id, full_name=u.full_name, username=u.username)
        for u in _accounts(ctx, school_id).values()
        if u.id not in taken and wanted in search_form(f"{u.full_name} {u.username}")
    ]
    return s.Accounts(items=items[:50])


def listing(
    ctx: Context, school_id: UUID, q: str | None, left: bool, cursor: str | None
) -> s.StaffPage:
    reach.view(ctx, school_id)
    gone = (Staff.left_on.is_not(None)) & (Staff.left_on < today(ctx))
    query = select(Staff).where(
        Staff.school_id == school_id,
        Staff.campus_id.in_(reach.campuses(ctx, school_id, "hr.view")),
        gone if left else ~gone,
    )
    if q and q.strip():
        query = query.where(
            or_(
                Staff.search_name.contains(search_form(q), autoescape=True),
                func.lower(Staff.employee_number) == q.strip().lower(),
            )
        )
    rows, next_cursor = paging.page(ctx.db, query, Staff.id, cursor, 50)
    return s.StaffPage(items=[s.Staff.model_validate(r) for r in rows], next_cursor=next_cursor)


def view(ctx: Context, staff_id: UUID) -> object:
    return reach.person(ctx, staff_id)


def _dates(ctx: Context, born_on: date, joined_on: date) -> None:
    if not date(1900, 1, 1) <= born_on < today(ctx):
        raise invalid("born_on", "invalid")
    if joined_on <= born_on:
        raise invalid("joined_on", "invalid")


def add(ctx: Context, school_id: UUID, body: s.StaffCreate) -> object:
    reach.view(ctx, school_id, "hr.manage")
    reach.change_campus(ctx, school_id, body.campus_id, "hr.manage")
    reach.lock(ctx, school_id)
    values = body.model_dump(exclude={"confirm_duplicate", "full_name"})
    if body.user_id:
        name = _account(ctx, school_id, body.user_id).full_name
    elif body.full_name:
        name = body.full_name
    else:
        raise invalid("full_name", "required")
    _dates(ctx, body.born_on, body.joined_on)
    same = select(Staff.left_on).where(
        Staff.school_id == school_id,
        Staff.search_name == search_form(name),
        Staff.born_on == body.born_on,
    )
    if not body.confirm_duplicate and (found := ctx.db.execute(same).all()):
        gone = all(left and left < today(ctx) for (left,) in found)
        raise conflict("former_staff" if gone else "possible_duplicate")
    settings = reach.settings(ctx, school_id)
    number = f"{settings.number_prefix}-{settings.next_number:04d}"
    settings.next_number += 1
    row = Staff(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=school_id,
        employee_number=number,
        full_name=name,
        search_name=search_form(name),
        version=1,
        **values,
    )
    ctx.db.add(row)
    ctx.db.flush()
    record(
        ctx, row, "hr_staff.added",
        name=name, designation=row.designation, joined_on=row.joined_on.isoformat(),
    )  # fmt: skip
    return row


def update(ctx: Context, staff_id: UUID, body: s.StaffUpdate) -> object:
    row = reach.person(ctx, staff_id, "hr.manage")
    reach.lock(ctx, row.school_id)
    row = reach.person(ctx, staff_id, "hr.manage")
    reach.change_campus(ctx, row.school_id, row.campus_id, "hr.manage")
    check_version(row, body.version)
    sent = body.model_dump(exclude_unset=True, exclude={"version"})
    sent = {k: v for k, v in sent.items() if v is not None or k in MAY_BE_EMPTY}
    changed = {k: v for k, v in sent.items() if getattr(row, k) != v}
    if "campus_id" in changed:
        reach.change_campus(ctx, row.school_id, changed["campus_id"], "hr.manage")
    if changed.get("user_id"):
        changed["full_name"] = _account(ctx, row.school_id, changed["user_id"]).full_name
    for key, value in changed.items():
        setattr(row, key, value)
    row.search_name = search_form(row.full_name)
    _dates(ctx, row.born_on, row.joined_on)
    ctx.db.flush()
    if changed:
        record(
            ctx, row, "hr_staff.updated",
            name=row.full_name, fields=", ".join(sorted(changed)),
        )  # fmt: skip
    return row


# Corrections


def _correction(row: StaffCorrection, staff: Staff) -> s.Correction:
    return s.Correction(
        id=row.id,
        staff_id=staff.id,
        full_name=staff.full_name,
        text=row.text,
        asked_at=row.asked_at,
        accepted=row.accepted,
        note=row.note,
    )


def _corrections(ctx: Context, *where: Any) -> s.Corrections:
    query = (
        select(StaffCorrection, Staff)
        .join(Staff, Staff.id == StaffCorrection.staff_id)
        .where(*where)
        .order_by(StaffCorrection.accepted.is_not(None), StaffCorrection.id.desc())
        .limit(200)
    )
    return s.Corrections(items=[_correction(c, p) for c, p in ctx.db.execute(query).tuples()])


def corrections(ctx: Context, school_id: UUID) -> s.Corrections:
    reach.view(ctx, school_id, "hr.manage")
    campuses = reach.campuses(ctx, school_id, "hr.manage")
    return _corrections(ctx, Staff.school_id == school_id, Staff.campus_id.in_(campuses))


def answer(ctx: Context, correction_id: UUID, body: s.CorrectionAnswer) -> s.Correction:
    row = ctx.db.get(StaffCorrection, correction_id, with_for_update=True)
    if row is None:
        raise not_found()
    staff = reach.person(ctx, row.staff_id, "hr.manage")
    reach.require_active_school(ctx, staff.school_id)
    if staff.user_id == ctx.user.id:
        raise conflict("own_request")
    if row.accepted is not None:
        raise conflict("already_decided")
    row.accepted, row.note, row.decided_by = body.accept, body.note or None, ctx.user.id
    ctx.db.flush()
    record(ctx, staff, "hr_correction.answered", accepted=body.accept)
    return _correction(row, staff)


def my_record(ctx: Context) -> s.MyRecord:
    staff = reach.own(ctx)
    return s.MyRecord(
        staff=s.Staff.model_validate(staff),
        corrections=_corrections(ctx, Staff.id == staff.id).items,
    )


def ask_correction(ctx: Context, body: s.CorrectionAsk) -> s.Correction:
    staff = reach.own(ctx)
    reach.lock(ctx, staff.school_id)
    staff = reach.own(ctx)
    waiting = (
        select(func.count())
        .select_from(StaffCorrection)
        .where(StaffCorrection.staff_id == staff.id, StaffCorrection.accepted.is_(None))
    )
    if (ctx.db.scalar(waiting) or 0) >= MAX_WAITING:
        raise invalid("text", "too_many")
    row = StaffCorrection(
        id=uuid7(), organization_id=ctx.organization.id, staff_id=staff.id, text=body.text
    )
    ctx.db.add(row)
    ctx.db.flush()
    ctx.db.refresh(row)
    record(ctx, staff, "hr_correction.asked")
    return _correction(row, staff)


# Documents


def _documents(ctx: Context, staff: Staff) -> s.Documents:
    query = (
        select(StaffDocument)
        .where(StaffDocument.staff_id == staff.id)
        .order_by(StaffDocument.id.desc())
    )
    return s.Documents(items=[s.Document.model_validate(r) for r in ctx.db.scalars(query)])


def documents(ctx: Context, staff_id: UUID) -> s.Documents:
    return _documents(ctx, reach.person(ctx, staff_id, "hr.document"))


def my_documents(ctx: Context) -> s.Documents:
    return _documents(ctx, reach.own(ctx))


def add_document(
    ctx: Context, staff_id: UUID, kind: str, expires_on: date | None, data: bytes
) -> object:
    staff = reach.person(ctx, staff_id, "hr.document")
    reach.require_active_school(ctx, staff.school_id)
    reach.lock(ctx, staff.school_id)
    staff = reach.person(ctx, staff_id, "hr.document")
    if len(_documents(ctx, staff).items) >= MAX_DOCUMENTS:
        raise invalid("file", "too_many")
    if len(data) > MAX_BYTES:
        raise invalid("file", "too_large")
    malware.scan(data)
    if data.startswith(b"%PDF-"):
        media_type, extension = "application/pdf", "pdf"
    else:
        data, media_type, extension = pictures.redraw(data, 3000, "JPEG"), "image/jpeg", "jpg"
    row = StaffDocument(
        id=uuid7(),
        organization_id=ctx.organization.id,
        staff_id=staff.id,
        kind=kind,
        expires_on=expires_on,
        file_key=storage.save(ctx.organization.id, "staff", extension, data),
        media_type=media_type,
        size=len(data),
        added_by=ctx.user.id,
    )
    ctx.db.add(row)
    ctx.db.flush()
    ctx.db.refresh(row)
    record(ctx, staff, "hr_document.added", kind=kind)
    return row


def _file(ctx: Context, staff: Staff, row: StaffDocument) -> tuple[bytes, str, str]:
    data = storage.read(ctx.organization.id, row.file_key)
    record(ctx, staff, "hr_document.viewed", kind=row.kind)
    return data, row.media_type, f"document.{row.file_key.rsplit('.', 1)[1]}"


def download(ctx: Context, document_id: UUID) -> tuple[bytes, str, str]:
    row = ctx.db.get(StaffDocument, document_id)
    if row is None:
        raise not_found()
    return _file(ctx, reach.person(ctx, row.staff_id, "hr.document"), row)


def download_mine(ctx: Context, document_id: UUID) -> tuple[bytes, str, str]:
    staff = reach.own(ctx)
    row = ctx.db.get(StaffDocument, document_id)
    if row is None or row.staff_id != staff.id:
        raise not_found()
    return _file(ctx, staff, row)
