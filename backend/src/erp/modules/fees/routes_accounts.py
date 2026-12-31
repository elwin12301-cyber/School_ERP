"""Accounts, receipts and requests. See contracts/openapi.yaml."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import Header

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.fees import accounts, collecting, requests
from erp.modules.fees import schemas as s

router = secure_router("Accounts")
Key = Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=100)]


@router.get(
    "/students/{student_id}/fees",
    operation_id="getFeeAccount",
    openapi_extra=allow("fee.view"),
    response_model=s.Account,
)
def get_fee_account(ctx: Ctx, student_id: UUID) -> object:
    """Dues, entries and balance of a student."""
    return accounts.view(ctx, student_id)


@router.post(
    "/fee-payments",
    operation_id="collectFees",
    openapi_extra=allow("fee.collect"),
    status_code=201,
    response_model=list[s.ReceiptOut],
)
def collect_fees(ctx: Ctx, key: Key, body: s.Collect) -> object:
    """Record money received for one or several students of a school, with a receipt for each."""
    return collecting.collect(ctx, key, body)


@router.post(
    "/students/{student_id}/fee-advance",
    operation_id="useAdvance",
    openapi_extra=allow("fee.collect"),
    response_model=s.Account,
)
def use_advance(ctx: Ctx, student_id: UUID, key: Key, body: s.UseAdvance) -> object:
    """Use an advance for dues."""
    return collecting.use_advance(ctx, student_id, key, body)


@router.get(
    "/fee-receipts/{receipt_id}",
    operation_id="getReceipt",
    openapi_extra=allow("fee.view"),
    response_model=s.ReceiptOut,
)
def get_receipt(ctx: Ctx, receipt_id: UUID) -> object:
    """One receipt."""
    return collecting.view(ctx, receipt_id)


@router.post(
    "/fee-receipts/{receipt_id}/print",
    operation_id="printReceipt",
    openapi_extra=allow("fee.view"),
    response_model=s.ReceiptOut,
)
def print_receipt(ctx: Ctx, receipt_id: UUID) -> object:
    """Count a printing. Every one after the first is a copy."""
    return collecting.print_(ctx, receipt_id)


@router.post(
    "/fee-entries/{entry_id}/cheque",
    operation_id="recordChequeResult",
    openapi_extra=allow("fee.collect"),
    response_model=s.Account,
)
def record_cheque_result(ctx: Ctx, entry_id: UUID, body: s.ChequeResult) -> object:
    """A cheque was cleared, or returned by the bank."""
    return collecting.cheque(ctx, entry_id, body)


@router.post(
    "/students/{student_id}/fee-requests",
    operation_id="askFeeRequest",
    openapi_extra=allow("fee.request"),
    tags=["Requests"],
    status_code=201,
    response_model=s.FeeRequestOut,
)
def ask_fee_request(ctx: Ctx, student_id: UUID, key: Key, body: s.RequestCreate) -> object:
    """Ask for a concession, reversal or refund."""
    return requests.ask(ctx, student_id, key, body)


@router.get(
    "/schools/{school_id}/fee-requests",
    operation_id="listFeeRequests",
    openapi_extra=allow("fee.view"),
    tags=["Requests"],
    response_model=s.RequestPage,
)
def list_fee_requests(
    ctx: Ctx,
    school_id: UUID,
    status: Literal["waiting", "approved", "refused", "withdrawn"] | None = None,
    student_id: UUID | None = None,
    cursor: str | None = None,
) -> object:
    """Requests, newest first."""
    return requests.listing(ctx, school_id, status, student_id, cursor)


@router.post(
    "/fee-requests/{fee_request_id}/decision",
    operation_id="decideFeeRequest",
    openapi_extra=allow("fee.approve"),
    tags=["Requests"],
    response_model=s.FeeRequestOut,
)
def decide_fee_request(ctx: Ctx, fee_request_id: UUID, body: s.Decision) -> object:
    """Approve or refuse. Never by the person who asked."""
    return requests.decide(ctx, fee_request_id, body)


@router.post(
    "/fee-requests/{fee_request_id}/withdraw",
    operation_id="withdrawFeeRequest",
    openapi_extra=allow("fee.request"),
    tags=["Requests"],
    response_model=s.FeeRequestOut,
)
def withdraw_fee_request(ctx: Ctx, fee_request_id: UUID) -> object:
    """Take back your own waiting request."""
    return requests.withdraw(ctx, fee_request_id)
