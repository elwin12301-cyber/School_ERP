"""A guardian pays (Story 4). The portal checks the child before it calls anything here."""

from datetime import timedelta
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import select, text

from erp.adapters.payments.base import KeysRefused, ProviderRefused, ProviderUnavailable
from erp.core import clock, idempotency
from erp.core.errors import AppError, conflict, invalid, not_found
from erp.core.request_context import Context
from erp.core.settings import get_settings
from erp.modules.fees import public as fees
from erp.modules.payments import common, confirming, schedule, setup
from erp.modules.payments.models import (
    OnlinePayment,
    OnlineRefund,
    PaymentAccount,
    PaymentAttempt,
    PaymentSettings,
)
from erp.modules.students import public as students
from erp.modules.students.public import Child

ENDS = timedelta(days=3)


def start(
    ctx: Context, child: Child, key: str, *, due_ids: list[UUID], expected: int,
    amount: int | None, again: bool,
) -> Any:  # fmt: skip
    """The server works out the amount. The guardian only says what was shown."""
    asked = {
        "student": str(child.student_id), "dues": [str(i) for i in due_ids],
        "expected": expected, "amount": amount, "again": again,
    }  # fmt: skip
    if earlier := idempotency.previous(ctx.db, f"startPayment:{ctx.user.id}", key, asked):
        return view(ctx, child, earlier)
    found = setup.taking(ctx, child.school_id)
    if found is None:
        raise conflict("payment_off")
    account, settings = found
    ctx.db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"),
        {"k": f"start-payment:{child.student_id}"},
    )
    if not again:
        _nothing_running(ctx, child, set(due_ids))
    dues = [(i, left) for i, left in fees.open_dues(ctx, child) if i in set(due_ids)]
    total = sum(left for _, left in dues)
    if len(dues) != len(due_ids) or total != expected:
        raise conflict("balance_changed")
    amount = _allowed(settings, total, amount)
    attempt = PaymentAttempt(
        id=uuid7(),
        organization_id=ctx.organization.id,
        account_id=account.id,
        school_id=child.school_id,
        student_id=child.student_id,
        user_id=ctx.user.id,
        amount=amount,
        lines={"dues": [[str(i), part] for i, part in _spread(dues, amount)]},
        status="started",
        started_at=clock.now(),
        expires_at=clock.now() + ENDS,
    )
    attempt.order_id = order(ctx, account, attempt)
    attempt.next_check_at = schedule.following(attempt.started_at)
    ctx.db.add(attempt)
    ctx.db.flush()
    schedule.payment(ctx.db, attempt.id, attempt.next_check_at)
    idempotency.remember(ctx.db, f"startPayment:{ctx.user.id}", key, asked, attempt.id)
    students.record(ctx, child.seen, "payment.started", new={"amount": amount})
    return _described(ctx, attempt, payable=True)


def _allowed(settings: PaymentSettings, total: int, amount: int | None) -> int:
    if amount is None or amount == total:
        amount = total
    elif not settings.part_payments:
        raise invalid("amount", "full_only")
    elif amount > total:
        raise invalid("amount", "above_total")
    elif amount < (settings.lowest_amount or 0):
        raise AppError(422, "below_lowest", fields={"amount": "below_lowest"})
    if amount < setup.SMALLEST:
        raise AppError(422, "below_lowest", fields={"amount": "below_lowest"})
    return amount


def _spread(dues: list[tuple[UUID, int]], amount: int) -> list[tuple[UUID, int]]:
    """Oldest dues first."""
    result = []
    for due, left in dues:
        part = min(left, amount)
        if part:
            result.append((due, part))
        amount -= part
    return result


def order(ctx: Context, account: PaymentAccount, attempt: PaymentAttempt) -> str:
    provider, keys = common.provider_of(account), common.keys_of(account)
    try:
        return provider.start_order(keys, attempt.amount, attempt.id.hex)
    except KeysRefused:
        # Keys that were changed at the provider. Staff see it, and nobody else tries in vain.
        account.status = "unchecked"
        raise AppError(503, "provider_unavailable", keep=True) from None
    except ProviderRefused, ProviderUnavailable:
        raise AppError(503, "provider_unavailable") from None


def _nothing_running(ctx: Context, child: Child, due_ids: set[UUID]) -> None:
    """Warns before the same dues are paid twice (scenario 4.8)."""
    for attempt in running(ctx, child):
        if not due_ids & _dues(attempt):
            continue
        try:
            progress = confirming.check(ctx, attempt)
        except ProviderRefused, ProviderUnavailable:
            raise conflict("payment_running") from None
        if attempt.status == "confirmed":
            raise AppError(409, "balance_changed", keep=True)  # it has just arrived
        if progress == "untried" and attempt.user_id == ctx.user.id:
            confirming.fail(ctx, attempt)  # the guardian left the provider's page
        elif progress != "finished" or attempt.status == "started":
            raise conflict("payment_running")


def running(ctx: Context, child: Child) -> list[PaymentAttempt]:
    row = PaymentAttempt
    query = select(row).where(
        row.student_id == child.student_id,
        row.school_id == child.school_id,
        row.status == "started",
        row.expires_at > clock.now(),
    )
    return list(ctx.db.scalars(query.order_by(row.id)))


def _dues(attempt: PaymentAttempt) -> set[UUID]:
    return {UUID(i) for i, _ in attempt.lines["dues"]}


def view(ctx: Context, child: Child, attempt_id: UUID) -> Any:
    """Asks the provider if there is no answer yet. Nobody sees the payments of the other parent."""
    row = PaymentAttempt
    query = select(row).where(
        row.id == attempt_id,
        row.student_id == child.student_id,
        row.school_id == child.school_id,
        row.user_id == ctx.user.id,
    )
    attempt = ctx.db.scalars(query).one_or_none()
    if attempt is None:
        raise not_found()
    payable = False
    if attempt.status != "confirmed" and clock.now() < attempt.expires_at:
        try:
            progress = confirming.check(ctx, attempt)
            payable = progress == "untried" and setup.taking(ctx, child.school_id) is not None
        except ProviderRefused, ProviderUnavailable:
            pass  # shown as being checked
    return _described(ctx, attempt, payable=payable)


def _described(ctx: Context, attempt: PaymentAttempt, *, payable: bool) -> dict[str, Any]:
    first = select(OnlinePayment.entry_id).where(OnlinePayment.attempt_id == attempt.id)
    entry = ctx.db.scalar(first.order_by(OnlinePayment.id).limit(1))
    receipts = fees.receipts_of(ctx, [entry] if entry else [])
    return {
        "id": attempt.id,
        "student_id": attempt.student_id,
        "amount": attempt.amount,
        "status": attempt.status,
        "started_at": attempt.started_at,
        "receipt_id": receipts[entry][0] if entry in receipts else None,
        "checkout": checkout(ctx, attempt) if payable else None,
    }


def checkout(ctx: Context, attempt: PaymentAttempt) -> dict[str, Any]:
    account = ctx.db.get_one(PaymentAccount, attempt.account_id)
    own = get_settings().organization_url(ctx.organization.slug)
    form = common.provider_of(account).checkout(
        common.keys_of(account),
        attempt.order_id,
        attempt.amount,
        ctx.grants.hierarchy.school_names[attempt.school_id],
        f"{own}/api/v1/payment-returns/{attempt.id}",
        f"{own}{page_of(attempt)}",
    )
    return {"address": form.address, "fields": form.fields}


def page_of(attempt: PaymentAttempt) -> str:
    if attempt.application_id:
        return f"/admissions/pay/{attempt.id}"
    return f"/family/pay/{attempt.student_id}/{attempt.id}"


def state(ctx: Context, child: Child) -> dict[str, Any]:
    """What the page of dues says about online payment."""
    found = setup.taking(ctx, child.school_id)
    settings = found[1] if found else None
    part = settings is not None and settings.part_payments
    refunds = ctx.db.execute(
        select(OnlineRefund.amount, OnlineRefund.created_at, OnlineRefund.status)
        .join(OnlinePayment, OnlinePayment.id == OnlineRefund.online_payment_id)
        .where(
            OnlinePayment.student_id == child.student_id,
            OnlinePayment.school_id == child.school_id,
            OnlineRefund.kind == "refund",
        )
        .order_by(OnlineRefund.id.desc())
    )
    zone = ctx.organization.time_zone
    return {
        "online": found is not None,
        "lowest_amount": max(settings.lowest_amount or 0, setup.SMALLEST) if settings and part
        else None,
        "refunds": [
            {"amount": amount, "on": schedule.local_day(at, zone), "status": status}
            for amount, at, status in refunds
        ],
        "being_checked": {i for a in running(ctx, child) if a.tried for i in _dues(a)},
    }  # fmt: skip
