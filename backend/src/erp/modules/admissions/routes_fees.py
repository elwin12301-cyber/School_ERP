"""Fees of applicants. See contracts/openapi.yaml."""

from typing import Literal
from uuid import UUID

from erp.core.idempotency import IdempotencyKey
from erp.core.paging import Cursor
from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.admissions import fees
from erp.modules.admissions import schemas as s

router = secure_router("Applicant fees")


@router.get(
    "/admissions/schools/{school_id}/fee-applications",
    operation_id="listApplicantFees",
    openapi_extra=allow("admission.fee"),
    response_model=s.FeePage,
)
def list_applicant_fees(
    ctx: Ctx, school_id: UUID, q: str | None = None, cursor: Cursor = None
) -> object:
    """Applications of classes that ask for a fee."""
    return fees.listing(ctx, school_id, q, cursor)


@router.post(
    "/admission-applications/{application_id}/payments",
    operation_id="takeApplicantFee",
    openapi_extra=allow("admission.fee"),
    status_code=201,
    response_model=s.Receipt,
)
def take_applicant_fee(
    ctx: Ctx, application_id: UUID, body: s.TakeFee, key: IdempotencyKey = None
) -> object:
    """Take a fee at the office."""
    return fees.take(ctx, application_id, key, body)


@router.get(
    "/applicant-money/{money_id}",
    operation_id="getApplicantReceipt",
    openapi_extra=allow("admission.fee"),
    response_model=s.Receipt,
)
def get_applicant_receipt(ctx: Ctx, money_id: UUID) -> object:
    """One receipt."""
    return fees.receipt(ctx, money_id)


@router.get(
    "/apply/application/receipts/{money_id}",
    operation_id="getMyReceipt",
    openapi_extra=allow("applicant"),
    response_model=s.Receipt,
)
def get_my_receipt(ctx: Ctx, money_id: UUID) -> object:
    """A family's own receipt."""
    return fees.my_receipt(ctx, money_id)


@router.post(
    "/applicant-money/{money_id}/refunds",
    operation_id="askApplicantRefund",
    openapi_extra=allow("fee.request"),
    status_code=201,
    response_model=s.Refund,
)
def ask_applicant_refund(ctx: Ctx, money_id: UUID, body: s.RefundAsk) -> object:
    """Ask to give money back."""
    return fees.ask_refund(ctx, money_id, body)


@router.get(
    "/admissions/schools/{school_id}/applicant-refunds",
    operation_id="listApplicantRefunds",
    openapi_extra=allow("fee.view"),
    response_model=list[s.Refund],
)
def list_applicant_refunds(
    ctx: Ctx,
    school_id: UUID,
    status: Literal["waiting", "approved", "refused", "withdrawn"] | None = None,
) -> object:
    """Refunds of applicants."""
    return fees.refunds(ctx, school_id, status)


@router.post(
    "/applicant-refunds/{refund_id}/decision",
    operation_id="decideApplicantRefund",
    openapi_extra=allow("fee.approve"),
    response_model=s.Refund,
)
def decide_applicant_refund(ctx: Ctx, refund_id: UUID, body: s.RefundDecision) -> object:
    """Approve or refuse, by a second person."""
    return fees.decide_refund(ctx, refund_id, body)
