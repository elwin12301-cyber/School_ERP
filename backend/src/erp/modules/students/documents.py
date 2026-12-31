"""Copies of documents (FR-030, research R12). Hidden completely without the permission."""

from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import select

from erp.adapters import malware, pictures, storage
from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.access import public as access
from erp.modules.identity import public as identity
from erp.modules.students import people, visibility
from erp.modules.students.models import Admission, StudentDocument
from erp.modules.students.visibility import Seen

MAX_BYTES = 10 * 1024 * 1024


def _shared(ctx: Context, seen: Seen) -> list[StudentDocument]:
    """Documents belong to the school that received them."""
    rows = ctx.db.execute(
        select(StudentDocument, Admission)
        .join(Admission, Admission.id == StudentDocument.admission_id)
        .where(StudentDocument.student_id == seen.student.id)
        .order_by(StudentDocument.added_at.desc(), StudentDocument.id)
    )
    return [
        document
        for document, admission in rows
        if ctx.grants.allows(
            "student.view_restricted", access.campus(admission.school_id, admission.campus_id)
        )
        or admission.id == seen.admission.id
    ]


def _described(ctx: Context, rows: list[StudentDocument]) -> list[dict[str, Any]]:
    people_ = identity.get_users(ctx.db, {r.added_by for r in rows})
    return [
        {
            **{f: getattr(r, f) for f in ("id", "admission_id", "name", "media_type", "size")},
            "added_by": people_[r.added_by].full_name,
            "added_at": r.added_at,
        }
        for r in rows
    ]


def listing(ctx: Context, student_id: UUID) -> Any:
    seen = visibility.see(ctx, student_id)
    access.require(ctx.grants, "student.view_restricted", seen.scope)
    return _described(ctx, _shared(ctx, seen))


def add(ctx: Context, student_id: UUID, name: str, data: bytes) -> Any:
    seen = visibility.change(ctx, student_id, "student.manage", own_history=True)
    access.require(ctx.grants, "student.view_restricted", seen.scope)
    name = " ".join(name.split())
    if not 1 <= len(name) <= 100:
        raise invalid("name", "required" if not name else "too_long")
    if len(data) > MAX_BYTES:
        raise invalid("file", "too_large")
    malware.scan(data)
    if data.startswith(b"%PDF-"):
        media_type, extension = "application/pdf", "pdf"
    else:
        data, media_type, extension = pictures.redraw(data, 3000, "JPEG"), "image/jpeg", "jpg"
    row = StudentDocument(
        id=uuid7(),
        organization_id=ctx.organization.id,
        student_id=student_id,
        admission_id=seen.admission.id,
        name=name,
        file_key=storage.save(ctx.organization.id, "document", extension, data),
        media_type=media_type,
        size=len(data),
        added_by=ctx.user.id,
    )
    ctx.db.add(row)
    ctx.db.flush()
    ctx.db.refresh(row)
    visibility.record(ctx, seen, "document.added", new={"document": name})
    return _described(ctx, [row])[0]


def _find(ctx: Context, document_id: UUID) -> tuple[Seen, StudentDocument]:
    row = ctx.db.scalars(
        select(StudentDocument).where(StudentDocument.id == document_id)
    ).one_or_none()
    if row is None:
        raise not_found()
    seen = visibility.see(ctx, row.student_id)
    if not seen.restricted or row not in _shared(ctx, seen):
        raise not_found()
    return seen, row


def download(ctx: Context, document_id: UUID) -> tuple[bytes, str, str]:
    seen, row = _find(ctx, document_id)
    data = storage.read(ctx.organization.id, row.file_key)
    visibility.record(ctx, seen, "document.viewed", new={"document": row.name})
    return data, row.media_type, f"document.{row.file_key.rsplit('.', 1)[1]}"


def remove(ctx: Context, document_id: UUID) -> None:
    _, row = _find(ctx, document_id)
    seen = visibility.change(ctx, row.student_id, "student.manage", own_history=True)
    if row.admission_id != seen.admission.id:
        raise not_found()
    used = select(Admission.id).where(Admission.certificate_document_id == row.id)
    if ctx.db.scalar(used):
        raise conflict("in_use")
    ctx.db.delete(row)
    ctx.db.flush()
    people.delete_files(ctx, row.file_key)
    visibility.record(ctx, seen, "document.deleted", old={"document": row.name})
