"""A family pays a fee of admission (feature 008, research R5).

The family has no account: the session opens one application, and only its own attempts.
"""

from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import select

from erp.adapters.payments.base import ProviderRefused, ProviderUnavailable
from erp.core import clock, idempotency
from erp.core.errors import AppError, conflict, not_found
from erp.core.request_context import Context
from erp.modules.admissions import public as admissions
from erp.modules.fees import public as fees
from erp.modules.payments import attempts, common, confirming, schedule, setup
from erp.modules.payments.models import OnlinePayment, PaymentAttempt


def _open_for(ctx: Context, school_id: UUID) -> bool:
    return setup.taking(ctx, school_id) is not None


admissions.register_online(_open_for)


def start(ctx: Context, key: str | None, kind: str, expected: int) -> Any:
    who = admissions.mine(ctx)
    asked = {"kind": kind, "expected": expected}
    scope = f"startApplicantPayment:{who.application_id}"
    if earlier := idempotency.previous(ctx.db, scope, key, asked):
        return view(ctx, earlier)
    found = setup.taking(ctx, who.school_id)
    if found is None:
        raise conflict("payment_off")
    common.require_open(ctx, who.school_id)
    account, _ = found
    _nothing_running(ctx, who.application_id, kind)
    amount = admissions.price(ctx, who.application_id, kind)
    if amount != expected:
        raise conflict("changed")
    attempt = PaymentAttempt(
        id=uuid7(),
        organization_id=ctx.organization.id,
        account_id=account.id,
        school_id=who.school_id,
        application_id=who.application_id,
        amount=amount,
        lines={"kind": kind},
        status="started",
        started_at=clock.now(),
        expires_at=clock.now() + attempts.ENDS,
    )
    attempt.order_id = attempts.order(ctx, account, attempt)
    attempt.next_check_at = schedule.following(attempt.started_at)
    ctx.db.add(attempt)
    ctx.db.flush()
    schedule.payment(ctx.db, attempt.id, attempt.next_check_at)
    idempotency.remember(ctx.db, scope, key, asked, attempt.id)
    admissions.record(ctx, who.application_id, "payment.started", kind, amount=amount)
    return _described(ctx, attempt, payable=True)


def _nothing_running(ctx: Context, application_id: UUID, kind: str) -> None:
    """The same fee is not paid twice."""
    row = PaymentAttempt
    query = select(row).where(
        row.application_id == application_id,
        row.status == "started",
        row.expires_at > clock.now(),
    )
    for attempt in list(ctx.db.scalars(query)):
        if attempt.lines["kind"] != kind:
            continue
        try:
            progress = confirming.check(ctx, attempt)
        except ProviderRefused, ProviderUnavailable:
            raise conflict("payment_running") from None
        if attempt.status == "confirmed":
            raise AppError(409, "already_paid", keep=True)  # it has just arrived
        if progress == "untried":
            confirming.fail(ctx, attempt)  # the family left the provider's page
        elif progress == "trying":
            raise conflict("payment_running")


def view(ctx: Context, attempt_id: UUID) -> Any:
    """Asks the provider if there is no answer yet."""
    row = PaymentAttempt
    query = select(row).where(row.id == attempt_id, row.application_id == ctx.applicant_id)
    attempt = ctx.db.scalars(query).one_or_none()
    if attempt is None:
        raise not_found()
    payable = False
    if attempt.status != "confirmed" and clock.now() < attempt.expires_at:
        try:
            progress = confirming.check(ctx, attempt)
            payable = progress == "untried" and _open_for(ctx, attempt.school_id)
        except ProviderRefused, ProviderUnavailable:
            pass  # shown as being checked
    return _described(ctx, attempt, payable=payable)


def _described(ctx: Context, attempt: PaymentAttempt, *, payable: bool) -> dict[str, Any]:
    first = select(OnlinePayment.applicant_money_id).where(OnlinePayment.attempt_id == attempt.id)
    money = ctx.db.scalar(first.order_by(OnlinePayment.id).limit(1))
    return {
        "id": attempt.id,
        "amount": attempt.amount,
        "status": attempt.status,
        "receipt_number": fees.applicants.numbers(ctx, [money]).get(money) if money else None,
        "checkout": attempts.checkout(ctx, attempt) if payable else None,
    }
