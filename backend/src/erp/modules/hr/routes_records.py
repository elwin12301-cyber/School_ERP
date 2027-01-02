"""Staff records, corrections and documents. See contracts/openapi.yaml."""

from datetime import date
from typing import Annotated, Any
from uuid import UUID

from fastapi import File, Form, Response, UploadFile

from erp.core.paging import Cursor
from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.hr import records
from erp.modules.hr import schemas as s

router = secure_router("Staff")
Upload = Annotated[UploadFile, File()]
STAFF = "/hr/schools/{school_id}/staff"
ONE = "/hr/staff/{staff_id}"
DOCUMENTS = "/hr/staff/{staff_id}/documents"
FILE_TYPES: dict[int | str, dict[str, Any]] = {
    200: {"content": {"application/pdf": {}, "image/jpeg": {}}}
}


def _attachment(data: bytes, media_type: str, name: str) -> Response:
    """Browsers save it, and never open it inside the application."""
    return Response(
        data,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{name}"',
            "Content-Security-Policy": "default-src 'none'; sandbox",
            "Cache-Control": "no-store",
        },
    )


@router.get(
    STAFF, operation_id="listStaff", openapi_extra=allow("hr.view"), response_model=s.StaffPage
)
def list_staff(
    ctx: Ctx, school_id: UUID, q: str | None = None, left: bool = False, cursor: Cursor = None
) -> object:
    """Staff of a school."""
    return records.listing(ctx, school_id, q, left, cursor)


@router.post(
    STAFF, operation_id="addStaff", openapi_extra=allow("hr.manage"), response_model=s.Staff
)
def add_staff(ctx: Ctx, school_id: UUID, body: s.StaffCreate) -> object:
    """Add a person."""
    return records.add(ctx, school_id, body)


@router.get(
    "/hr/schools/{school_id}/accounts",
    operation_id="listAccountsWithoutRecord",
    openapi_extra=allow("hr.manage"),
    response_model=s.Accounts,
)
def list_accounts(ctx: Ctx, school_id: UUID, q: str | None = None) -> object:
    """Accounts that no staff record is linked to."""
    return records.accounts(ctx, school_id, q)


@router.get(ONE, operation_id="getStaff", openapi_extra=allow("hr.view"), response_model=s.Staff)
def get_staff(ctx: Ctx, staff_id: UUID) -> object:
    """One record."""
    return records.view(ctx, staff_id)


@router.patch(
    ONE, operation_id="updateStaff", openapi_extra=allow("hr.manage"), response_model=s.Staff
)
def update_staff(ctx: Ctx, staff_id: UUID, body: s.StaffUpdate) -> object:
    """Change a record."""
    return records.update(ctx, staff_id, body)


@router.get(
    "/hr/schools/{school_id}/corrections",
    operation_id="listStaffCorrections",
    openapi_extra=allow("hr.manage"),
    response_model=s.Corrections,
)
def list_corrections(ctx: Ctx, school_id: UUID) -> object:
    """Corrections staff asked for."""
    return records.corrections(ctx, school_id)


@router.post(
    "/hr/corrections/{correction_id}",
    operation_id="answerCorrection",
    openapi_extra=allow("hr.manage"),
    response_model=s.Correction,
)
def answer_correction(ctx: Ctx, correction_id: UUID, body: s.CorrectionAnswer) -> object:
    """Accept or refuse one."""
    return records.answer(ctx, correction_id, body)


@router.get(
    DOCUMENTS,
    operation_id="listStaffDocuments",
    openapi_extra=allow("hr.document"),
    response_model=s.Documents,
)
def list_documents(ctx: Ctx, staff_id: UUID) -> object:
    """Documents of a person."""
    return records.documents(ctx, staff_id)


@router.post(
    DOCUMENTS,
    operation_id="addStaffDocument",
    openapi_extra=allow("hr.document", large=True),
    response_model=s.Document,
)
def add_document(
    ctx: Ctx,
    staff_id: UUID,
    file: Upload,
    kind: Annotated[s.DocumentKind, Form()],
    expires_on: Annotated[date | None, Form()] = None,
) -> object:
    """Scan and store a document."""
    return records.add_document(
        ctx, staff_id, kind, expires_on, file.file.read(records.MAX_BYTES + 1)
    )


@router.get(
    "/hr/documents/{document_id}",
    operation_id="downloadStaffDocument",
    openapi_extra=allow("hr.document"),
    response_class=Response,
    responses=FILE_TYPES,
)
def download_document(ctx: Ctx, document_id: UUID) -> Response:
    """The file. The viewing is recorded."""
    return _attachment(*records.download(ctx, document_id))


@router.get(
    "/me/staff",
    operation_id="getMyStaffRecord",
    openapi_extra=allow("session"),
    response_model=s.MyRecord,
)
def my_record(ctx: Ctx) -> object:
    """My own record."""
    return records.my_record(ctx)


@router.post(
    "/me/staff/corrections",
    operation_id="askStaffCorrection",
    openapi_extra=allow("session"),
    response_model=s.Correction,
)
def ask_correction(ctx: Ctx, body: s.CorrectionAsk) -> object:
    """Ask for a correction to my record."""
    return records.ask_correction(ctx, body)


@router.get(
    "/me/staff/documents",
    operation_id="listMyStaffDocuments",
    openapi_extra=allow("session"),
    response_model=s.Documents,
)
def my_documents(ctx: Ctx) -> object:
    """My own documents."""
    return records.my_documents(ctx)


@router.get(
    "/me/staff/documents/{document_id}",
    operation_id="downloadMyStaffDocument",
    openapi_extra=allow("session"),
    response_class=Response,
    responses=FILE_TYPES,
)
def download_my_document(ctx: Ctx, document_id: UUID) -> Response:
    """One of my own documents. The viewing is recorded."""
    return _attachment(*records.download_mine(ctx, document_id))
