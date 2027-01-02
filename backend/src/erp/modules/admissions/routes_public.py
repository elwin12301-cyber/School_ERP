"""The public pages and what a family does with its own application. See contracts/openapi.yaml."""

from typing import Annotated
from uuid import UUID

from fastapi import File, Form, UploadFile

from erp.core.idempotency import IdempotencyKey
from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.admissions import applying, files
from erp.modules.admissions import schemas as s

router = secure_router("Public")
Upload = Annotated[UploadFile, File()]


@router.get(
    "/apply/schools",
    operation_id="listApplySchools",
    openapi_extra=allow("public"),
    response_model=list[s.PublicSchool],
)
def list_apply_schools(ctx: Ctx) -> object:
    """Schools that take applications, with what they ask."""
    return applying.schools(ctx)


@router.post(
    "/apply/schools/{school_id}/applications",
    operation_id="sendApplication",
    openapi_extra=allow("public"),
    status_code=201,
    response_model=s.Sent,
)
def send_application(
    ctx: Ctx, school_id: UUID, body: s.ApplicationSend, key: IdempotencyKey = None
) -> object:
    """Send an application. The code is shown only in this answer."""
    return applying.send(ctx, school_id, body, key)


@router.post(
    "/apply/open",
    operation_id="openApplication",
    openapi_extra=allow("public"),
    response_model=s.MyApplication,
)
def open_application(ctx: Ctx, body: s.Open) -> object:
    """Come back with number and code."""
    return applying.open_(ctx, body)


@router.post(
    "/apply/close",
    operation_id="closeApplication",
    openapi_extra=allow("applicant"),
    status_code=204,
)
def close_application(ctx: Ctx) -> None:
    """Leave."""
    applying.close(ctx)


@router.get(
    "/apply/application",
    operation_id="getMyApplication",
    openapi_extra=allow("applicant"),
    response_model=s.MyApplication,
)
def get_my_application(ctx: Ctx) -> object:
    """Where the application stands."""
    return applying.view(ctx)


@router.post(
    "/apply/application/documents",
    operation_id="addMyDocument",
    openapi_extra=allow("applicant", large=True),
    status_code=201,
    response_model=s.MyApplication,
)
def add_my_document(ctx: Ctx, file: Upload, kind: Annotated[s.DocumentKind, Form()]) -> object:
    """Add a file, which is scanned first."""
    return applying.add_document(ctx, kind, file.file.read(files.MAX_BYTES + 1))


@router.post(
    "/apply/application/offer",
    operation_id="answerOffer",
    openapi_extra=allow("applicant"),
    response_model=s.MyApplication,
)
def answer_offer(ctx: Ctx, body: s.OfferAnswer) -> object:
    """Accept or decline the offer."""
    return applying.answer_offer(ctx, body.accept)


@router.post(
    "/apply/application/withdraw",
    operation_id="withdrawMyApplication",
    openapi_extra=allow("applicant"),
    response_model=s.MyApplication,
)
def withdraw_my_application(ctx: Ctx) -> object:
    """Withdraw the application."""
    return applying.withdraw(ctx)
