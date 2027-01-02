"""Enquiries, for staff and from the public form. See contracts/openapi.yaml."""

from typing import Literal
from uuid import UUID

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.admissions import enquiries
from erp.modules.admissions import schemas as s

router = secure_router("Enquiries and reports")
public = secure_router("Public")
ENQUIRIES = "/admissions/schools/{school_id}/enquiries"


@router.get(
    ENQUIRIES,
    operation_id="listEnquiries",
    openapi_extra=allow("admission.view"),
    response_model=s.EnquiryPage,
)
def list_enquiries(
    ctx: Ctx,
    school_id: UUID,
    status: Literal["open", "applied", "closed"] | None = None,
    due: bool = False,
    cursor: str | None = None,
) -> object:
    """Enquiries of a school, or those to call today."""
    return enquiries.listing(ctx, school_id, status, due, cursor)


@router.post(
    ENQUIRIES,
    operation_id="addEnquiry",
    openapi_extra=allow("admission.handle"),
    status_code=201,
    response_model=s.EnquiryOut,
)
def add_enquiry(ctx: Ctx, school_id: UUID, body: s.EnquiryCreate) -> object:
    """Record a call or a visit."""
    return enquiries.add(ctx, school_id, body)


@router.patch(
    "/enquiries/{enquiry_id}",
    operation_id="updateEnquiry",
    openapi_extra=allow("admission.handle"),
    response_model=s.EnquiryOut,
)
def update_enquiry(ctx: Ctx, enquiry_id: UUID, body: s.EnquiryUpdate) -> object:
    """Change the next date or the notes, close it or open it again."""
    return enquiries.update(ctx, enquiry_id, body)


@public.post(
    "/apply/schools/{school_id}/enquiries",
    operation_id="sendEnquiry",
    openapi_extra=allow("public"),
    status_code=204,
)
def send_enquiry(ctx: Ctx, school_id: UUID, body: s.PublicEnquiry) -> None:
    """The short enquiry form of a school."""
    enquiries.send(ctx, school_id, body)
