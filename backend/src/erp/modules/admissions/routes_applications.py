"""Applications as the office sees them. See contracts/openapi.yaml."""

from typing import Annotated
from uuid import UUID

from fastapi import File, Form, Response, UploadFile

from erp.core.paging import Cursor
from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.admissions import applications, files
from erp.modules.admissions import schemas as s
from erp.modules.students import public as students

router = secure_router("Applications")
Upload = Annotated[UploadFile, File()]
LIST = "/admissions/schools/{school_id}/applications"
ONE = "/admission-applications/{application_id}"


@router.get(
    LIST,
    operation_id="listApplications",
    openapi_extra=allow("admission.view"),
    response_model=s.ApplicationPage,
)
def list_applications(
    ctx: Ctx,
    school_id: UUID,
    round_id: UUID | None = None,
    round_class_id: UUID | None = None,
    state: s.State | None = None,
    missing: bool | None = None,
    q: str | None = None,
    cursor: Cursor = None,
    holding: bool = False,
) -> object:
    """Applications, newest first."""
    return applications.listing(
        ctx,
        school_id,
        round_id=round_id,
        round_class_id=round_class_id,
        state=state,
        missing=missing,
        q=q,
        cursor=cursor,
        holding=holding,
    )


@router.post(
    LIST,
    operation_id="enterApplication",
    openapi_extra=allow("admission.handle"),
    status_code=201,
    response_model=s.Application,
)
def enter_application(ctx: Ctx, school_id: UUID, body: s.ApplicationCreate) -> object:
    """Enter an application for a family."""
    return applications.enter(ctx, school_id, body)


@router.get(
    ONE,
    operation_id="getApplication",
    openapi_extra=allow("admission.view"),
    response_model=s.Application,
)
def get_application(ctx: Ctx, application_id: UUID) -> object:
    """One application."""
    return applications.view(ctx, application_id)


@router.patch(
    ONE,
    operation_id="updateApplication",
    openapi_extra=allow("admission.handle"),
    response_model=s.Application,
)
def update_application(ctx: Ctx, application_id: UUID, body: s.ApplicationUpdate) -> object:
    """Correct, mark as checked, or withdraw."""
    return applications.update(ctx, application_id, body)


@router.post(
    f"{ONE}/overrides",
    operation_id="overrideCheck",
    openapi_extra=allow("admission.handle"),
    response_model=s.Application,
)
def override_check(ctx: Ctx, application_id: UUID, body: s.Override) -> object:
    """Accept a check that is not met, with a reason."""
    return applications.override(ctx, application_id, body)


@router.post(
    f"{ONE}/documents",
    operation_id="addApplicantDocument",
    openapi_extra=allow("admission.handle", large=True),
    status_code=201,
    response_model=s.Application,
)
def add_applicant_document(
    ctx: Ctx, application_id: UUID, file: Upload, kind: Annotated[s.DocumentKind, Form()]
) -> object:
    """Add a file at the office."""
    data = file.file.read(files.MAX_BYTES + 1)
    return applications.add_document(ctx, application_id, kind, data)


@router.post(
    f"{ONE}/document-requests",
    operation_id="requestDocument",
    openapi_extra=allow("admission.handle"),
    status_code=201,
    response_model=s.Application,
)
def request_document(ctx: Ctx, application_id: UUID, body: s.DocumentRequest) -> object:
    """Ask the family for a file."""
    return applications.request_document(ctx, application_id, body)


@router.post(
    f"{ONE}/code",
    operation_id="newApplicationCode",
    openapi_extra=allow("admission.handle"),
    status_code=201,
    response_model=s.NewCode,
)
def new_application_code(ctx: Ctx, application_id: UUID) -> object:
    """A new code for a family that lost its own."""
    return applications.new_code(ctx, application_id)


@router.get(
    "/applicant-documents/{document_id}",
    operation_id="downloadApplicantDocument",
    openapi_extra=allow("admission.view"),
    response_class=Response,
)
def download_applicant_document(ctx: Ctx, document_id: UUID) -> Response:
    """Open a file."""
    data, media_type, name = applications.download(ctx, document_id)
    return students.download(data, media_type, name)


@router.post(
    "/applicant-documents/{document_id}/checked",
    operation_id="checkApplicantDocument",
    openapi_extra=allow("admission.handle"),
    response_model=s.Application,
)
def check_applicant_document(ctx: Ctx, document_id: UUID) -> object:
    """Mark as checked."""
    return applications.check_document(ctx, document_id)
