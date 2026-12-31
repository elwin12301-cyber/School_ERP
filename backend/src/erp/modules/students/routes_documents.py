"""Documents and consents. See contracts/openapi.yaml."""

from typing import Annotated
from uuid import UUID

from fastapi import File, Form, Response, UploadFile

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.students import consents, documents
from erp.modules.students import schemas as s
from erp.modules.students.files import download

router = secure_router("Documents and consents")
Upload = Annotated[UploadFile, File()]
MAX_FILE = 10 * 1024 * 1024


@router.get(
    "/students/{student_id}/documents",
    operation_id="listDocuments",
    openapi_extra=allow("student.view_restricted"),
    response_model=list[s.Document],
)
def list_documents(ctx: Ctx, student_id: UUID) -> object:
    """Documents of a student."""
    return documents.listing(ctx, student_id)


@router.post(
    "/students/{student_id}/documents",
    operation_id="addDocument",
    openapi_extra=allow("student.manage", large=True),
    status_code=201,
    response_model=s.Document,
)
def add_document(ctx: Ctx, student_id: UUID, file: Upload, name: Annotated[str, Form()]) -> object:
    """Scan and store a document. Also needs student.view_restricted."""
    return documents.add(ctx, student_id, name, file.file.read(MAX_FILE + 1))


@router.get(
    "/student-documents/{document_id}/file",
    operation_id="downloadDocument",
    openapi_extra=allow("student.view_restricted"),
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}, "image/jpeg": {}}}},
)
def download_document(ctx: Ctx, document_id: UUID) -> Response:
    """The file. The viewing is recorded."""
    data, media_type, name = documents.download(ctx, document_id)
    return download(data, media_type, name)


@router.delete(
    "/student-documents/{document_id}",
    operation_id="deleteDocument",
    openapi_extra=allow("student.manage"),
    status_code=204,
)
def delete_document(ctx: Ctx, document_id: UUID) -> None:
    """Delete a document. Also needs student.view_restricted."""
    documents.remove(ctx, document_id)


@router.get(
    "/students/{student_id}/consents",
    operation_id="listConsents",
    openapi_extra=allow("student.view_personal"),
    response_model=s.Consents,
)
def list_consents(ctx: Ctx, student_id: UUID) -> object:
    """Privacy notice and consents, present state and history."""
    return consents.listing(ctx, student_id)


@router.post(
    "/students/{student_id}/consents",
    operation_id="recordConsent",
    openapi_extra=allow("student.manage"),
    status_code=201,
    response_model=s.Consents,
)
def record_consent(ctx: Ctx, student_id: UUID, body: s.ConsentCreate) -> object:
    """Record a notice received, or a consent given or withdrawn."""
    return consents.add(ctx, student_id, body)


@router.get(
    "/schools/{school_id}/consent-purposes",
    operation_id="listConsentPurposes",
    openapi_extra=allow("student.view_personal"),
    response_model=list[s.ConsentPurpose],
)
def list_consent_purposes(ctx: Ctx, school_id: UUID) -> object:
    """Purposes defined by the school."""
    return consents.purposes(ctx, school_id)


@router.post(
    "/schools/{school_id}/consent-purposes",
    operation_id="createConsentPurpose",
    openapi_extra=allow("student.settings"),
    status_code=201,
    response_model=s.ConsentPurpose,
)
def create_consent_purpose(ctx: Ctx, school_id: UUID, body: s.ConsentPurposeCreate) -> object:
    """Add a purpose."""
    return consents.add_purpose(ctx, school_id, body)


@router.patch(
    "/consent-purposes/{purpose_id}",
    operation_id="updateConsentPurpose",
    openapi_extra=allow("student.settings"),
    response_model=s.ConsentPurpose,
)
def update_consent_purpose(ctx: Ctx, purpose_id: UUID, body: s.ConsentPurposeUpdate) -> object:
    """Change a purpose, or stop using it."""
    return consents.update_purpose(ctx, purpose_id, body)
