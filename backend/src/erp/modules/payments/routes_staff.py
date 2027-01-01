"""The school's payment account and its payments. See contracts/openapi.yaml of feature 007."""

from datetime import date
from typing import Literal
from uuid import UUID

from erp.core.paging import Cursor
from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.payments import listing, problems, settlements, setup
from erp.modules.payments import schemas as s

router = secure_router("Payments")


@router.get(
    "/schools/{school_id}/payment-setup",
    operation_id="getPaymentSetup",
    openapi_extra=allow("payment.view"),
    response_model=s.PaymentSetup,
)
def get_payment_setup(ctx: Ctx, school_id: UUID) -> object:
    """The connected account, without secrets."""
    return setup.view(ctx, school_id)


@router.put(
    "/schools/{school_id}/payment-account",
    operation_id="savePaymentAccount",
    openapi_extra=allow("payment.settings"),
    response_model=s.PaymentSetup,
)
def save_payment_account(ctx: Ctx, school_id: UUID, body: s.PaymentAccountSave) -> object:
    """Connect or replace the account. Checked with the provider first."""
    return setup.save_account(ctx, school_id, body)


@router.patch(
    "/schools/{school_id}/payment-settings",
    operation_id="savePaymentSettings",
    openapi_extra=allow("payment.settings"),
    response_model=s.PaymentSetup,
)
def save_payment_settings(ctx: Ctx, school_id: UUID, body: s.PaymentSettingsSave) -> object:
    """Turn online payment on or off; part payments."""
    return setup.save_settings(ctx, school_id, body)


@router.get(
    "/schools/{school_id}/online-payments",
    operation_id="listOnlinePayments",
    openapi_extra=allow("payment.view"),
    response_model=s.OnlinePaymentPage,
)
def list_online_payments(
    ctx: Ctx,
    school_id: UUID,
    status: Literal["started", "confirmed", "failed", "expired"] | None = None,
    first_day: date | None = None,
    last_day: date | None = None,
    student_id: UUID | None = None,
    cursor: Cursor = None,
) -> object:
    """Payments and attempts, newest first."""
    return listing.listing(ctx, school_id, status, first_day, last_day, student_id, cursor)


@router.post(
    "/payment-attempts/{attempt_id}/check",
    operation_id="checkPayment",
    openapi_extra=allow("payment.view"),
    response_model=s.OnlinePayment,
)
def check_payment(ctx: Ctx, attempt_id: UUID) -> object:
    """Ask the provider now."""
    return listing.check(ctx, attempt_id)


@router.get(
    "/schools/{school_id}/settlements",
    operation_id="listSettlements",
    openapi_extra=allow("payment.view"),
    response_model=s.SettlementPage,
)
def list_settlements(ctx: Ctx, school_id: UUID, cursor: Cursor = None) -> object:
    """Transfers to the bank, newest first."""
    return settlements.listing(ctx, school_id, cursor)


@router.get(
    "/settlements/{settlement_id}",
    operation_id="getSettlement",
    openapi_extra=allow("payment.view"),
    response_model=s.SettlementDetail,
)
def get_settlement(ctx: Ctx, settlement_id: UUID) -> object:
    """Lines of a transfer."""
    return settlements.view(ctx, settlement_id)


@router.get(
    "/schools/{school_id}/payment-problems",
    operation_id="listPaymentProblems",
    openapi_extra=allow("payment.view"),
    response_model=s.ProblemPage,
)
def list_payment_problems(
    ctx: Ctx,
    school_id: UUID,
    status: Literal["open", "done"] | None = None,
    cursor: Cursor = None,
) -> object:
    """Differences for a person to look at."""
    return problems.listing(ctx, school_id, status, cursor)


@router.post(
    "/payment-problems/{problem_id}/close",
    operation_id="closePaymentProblem",
    openapi_extra=allow("fee.collect"),
    response_model=s.Problem,
)
def close_payment_problem(ctx: Ctx, problem_id: UUID, body: s.ProblemClose) -> object:
    """Close with a note. Changes no money."""
    return problems.close(ctx, problem_id, body)
