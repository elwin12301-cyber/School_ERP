"""Documents of applicants. Nothing can be opened before it was scanned (FR-009)."""

from uuid import UUID, uuid7

from sqlalchemy import func, select

from erp.adapters import malware, pictures, storage
from erp.core import clock
from erp.core.errors import conflict, invalid
from erp.core.request_context import Context
from erp.modules.admissions.models import ApplicantDocument, Application, DocumentRequest

MAX_BYTES = 10 * 1024 * 1024
MOST = 12
OVER = ("admitted", "not_selected", "withdrawn")


def of(ctx: Context, application_id: UUID) -> list[ApplicantDocument]:
    query = select(ApplicantDocument).where(ApplicantDocument.application_id == application_id)
    return list(ctx.db.scalars(query.order_by(ApplicantDocument.id)))


def add(
    ctx: Context, row: Application, kind: str, data: bytes, by: UUID | None
) -> ApplicantDocument:
    """`row` is locked by the caller, so that two uploads cannot both be the last allowed."""
    if row.status in OVER:
        raise conflict("status_conflict")
    count = select(func.count(ApplicantDocument.id)).where(
        ApplicantDocument.application_id == row.id
    )
    if (ctx.db.scalar(count) or 0) >= MOST:
        raise invalid("file", "too_many")
    if len(data) > MAX_BYTES:
        raise invalid("file", "too_large")
    malware.scan(data)
    if data.startswith(b"%PDF-"):
        media_type, extension = "application/pdf", "pdf"
    else:
        data, media_type, extension = pictures.redraw(data, 3000, "JPEG"), "image/jpeg", "jpg"
    added = ApplicantDocument(
        id=uuid7(),
        organization_id=ctx.organization.id,
        application_id=row.id,
        kind=kind,
        file_key=storage.save(ctx.organization.id, "document", extension, data),
        media_type=media_type,
        size=len(data),
        added_by=by,
    )
    ctx.db.add(added)
    asked = select(DocumentRequest).where(
        DocumentRequest.application_id == row.id,
        DocumentRequest.kind == kind,
        DocumentRequest.done_at.is_(None),
    )
    for request in ctx.db.scalars(asked):
        request.done_at = clock.now()
    ctx.db.flush()
    ctx.db.refresh(added)
    return added
