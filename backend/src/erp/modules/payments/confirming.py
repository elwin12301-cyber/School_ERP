"""Only the provider's own answer makes a payment (FR-018 to FR-020, research R7).

A message, the guardian's return and a timer all end here: the provider is asked, and what it says
about this order on this account is entered. Asking twice, late or for nothing changes nothing.
"""

from typing import Literal
from uuid import UUID

from sqlalchemy import select

from erp.adapters.payments.base import Found
from erp.core import clock
from erp.core.request_context import Context
from erp.modules.admissions import public as admissions
from erp.modules.fees import public as fees
from erp.modules.payments import common, problems
from erp.modules.payments.models import OnlinePayment, PaymentAccount, PaymentAttempt

Progress = Literal["untried", "trying", "finished"]


def check(ctx: Context, attempt: PaymentAttempt) -> Progress:
    """Ask the provider and act on the answer. Raises if the provider does not give one."""
    account = ctx.db.get_one(PaymentAccount, attempt.account_id)
    found = [
        p
        for p in common.provider_of(account).payments_of(common.keys_of(account), attempt.order_id)
        if p.order_id == attempt.order_id
    ]
    paid = [p for p in found if p.status == "paid"]
    work = common.as_provider(ctx)
    for p in paid:
        if p.amount != attempt.amount or p.currency != "INR":
            problems.add(work, account, "other_amount", p.number, p.amount, attempt)
        else:
            _enter(work, attempt, p)
    if not paid and attempt.status == "started":
        common.lock_payer(ctx, attempt.student_id, attempt.application_id)
        if attempt.status == "started":
            attempt.tried = any(p.status == "pending" for p in found)
            if found and not attempt.tried:
                fail(work, attempt)
            ctx.db.flush()
    if attempt.status != "started" or paid:
        return "finished"
    return "trying" if attempt.tried else "untried"


def fail(ctx: Context, attempt: PaymentAttempt) -> None:
    """Not final: if the provider says later that it was paid, it is entered."""
    attempt.status = "failed"
    common.record_attempt(ctx, "payment.failed", attempt, amount=attempt.amount)


def _enter(ctx: Context, attempt: PaymentAttempt, paid: Found) -> None:
    """The entry, its receipt and the payment are saved together, and only once."""
    common.lock_payer(ctx, attempt.student_id, attempt.application_id)
    known = select(OnlinePayment.id).where(OnlinePayment.provider_payment_id == paid.number)
    if ctx.db.scalar(known):
        return
    if attempt.application_id:
        _enter_applicant(ctx, attempt, attempt.application_id, paid)
        return
    student_id = attempt.student_id
    assert student_id  # noqa: S101  an attempt is of a student or of an application
    wanted = [(UUID(i), amount) for i, amount in attempt.lines["dues"]]
    if attempt.status == "confirmed":
        wanted = []  # a second payment for one order. All of it is an advance
    entered = fees.enter(
        ctx, student_id, attempt.school_id, paid.amount, wanted, paid.paid_at, paid.number
    )
    ctx.db.add(
        OnlinePayment(
            organization_id=ctx.organization.id,
            attempt_id=attempt.id,
            account_id=attempt.account_id,
            school_id=attempt.school_id,
            student_id=student_id,
            provider_payment_id=paid.number,
            entry_id=entered.entry_id,
            amount=paid.amount,
            way=paid.way,
            paid_at=paid.paid_at,
            confirmed_at=clock.now(),
        )
    )
    _confirmed(ctx, attempt)
    common.record(
        ctx, "payment.confirmed", attempt.school_id, student_id, amount=paid.amount,
        receipt=entered.number, balance=entered.balance, way=paid.way, provider_number=paid.number,
    )  # fmt: skip


def _confirmed(ctx: Context, attempt: PaymentAttempt) -> None:
    if attempt.status != "confirmed":
        attempt.status, attempt.next_check_at, attempt.tried = "confirmed", None, False
    ctx.db.flush()


def _enter_applicant(
    ctx: Context, attempt: PaymentAttempt, application_id: UUID, paid: Found
) -> None:
    kind = attempt.lines["kind"]
    money_id = admissions.enter(ctx, application_id, kind, paid.amount, paid.number, paid.paid_at)
    ctx.db.add(
        OnlinePayment(
            organization_id=ctx.organization.id,
            attempt_id=attempt.id,
            account_id=attempt.account_id,
            school_id=attempt.school_id,
            application_id=application_id,
            applicant_money_id=money_id,
            provider_payment_id=paid.number,
            amount=paid.amount,
            way=paid.way,
            paid_at=paid.paid_at,
            confirmed_at=clock.now(),
        )
    )
    _confirmed(ctx, attempt)
    admissions.settle_late(ctx, application_id, money_id)
    common.record_attempt(
        ctx, "payment.confirmed", attempt, amount=paid.amount, way=paid.way,
        provider_number=paid.number,
    )  # fmt: skip
