"""Money that goes back (Story 7, research R9).

A refund is entered when a second person approves it, and sent by the same way the money came. If
the provider finally refuses, another entry cancels it.
"""

from uuid import UUID, uuid7

from sqlalchemy import select

from erp.adapters.payments.base import RefundState
from erp.core import clock
from erp.core.request_context import Context
from erp.modules.fees import public as fees
from erp.modules.payments import common, problems, schedule
from erp.modules.payments.models import (
    OnlinePayment,
    OnlineRefund,
    PaymentAccount,
    PaymentAttempt,
)
from erp.modules.students import public as students


class Refunds:
    def refund(
        self, ctx: Context, request_id: UUID, payment_id: UUID, refund_id: UUID, amount: int
    ) -> None:
        payment = ctx.db.scalars(
            select(OnlinePayment).where(OnlinePayment.entry_id == payment_id)
        ).one()
        row = OnlineRefund(
            id=uuid7(),
            organization_id=ctx.organization.id,
            online_payment_id=payment.id,
            request_id=request_id,
            kind="refund",
            entry_id=refund_id,
            amount=amount,
            status="sending",
            created_at=clock.now(),
        )
        _send(ctx, row)

    def refund_applicant(self, ctx: Context, money_id: UUID, refund_id: UUID, amount: int) -> None:
        payment = ctx.db.scalars(
            select(OnlinePayment).where(OnlinePayment.applicant_money_id == money_id)
        ).one()
        row = OnlineRefund(
            id=uuid7(),
            organization_id=ctx.organization.id,
            online_payment_id=payment.id,
            applicant_refund_id=refund_id,
            kind="refund",
            amount=amount,
            status="sending",
            created_at=clock.now(),
        )
        _send(ctx, row)

    def carried(self, ctx: Context, money_id: UUID, student_id: UUID, entry_id: UUID) -> None:
        payment = ctx.db.scalars(
            select(OnlinePayment).where(OnlinePayment.applicant_money_id == money_id)
        ).one()
        payment.student_id, payment.entry_id = student_id, entry_id
        ctx.db.flush()


def _send(ctx: Context, row: OnlineRefund) -> None:
    ctx.db.add(row)
    ctx.db.flush()
    schedule.refund(ctx.db, row.id, clock.now())


def ask(ctx: Context, row: OnlineRefund) -> None:
    """Send it, or ask what became of it. Sending again is safe: the provider knows our number."""
    payment = ctx.db.get_one(OnlinePayment, row.online_payment_id)
    account = ctx.db.get_one(PaymentAccount, payment.account_id)
    provider, keys = common.provider_of(account), common.keys_of(account)
    if row.provider_refund_id:
        state = provider.read_refund(keys, row.provider_refund_id)
    else:
        state = provider.refund(keys, payment.provider_payment_id, row.amount, row.id.hex)
    _apply(ctx, row, payment, state)


def _locked(ctx: Context, row: OnlineRefund, payment: OnlinePayment) -> bool:
    """Whether the refund is still under way, once nobody else changes it."""
    common.lock_payer(ctx, payment.student_id, payment.application_id)
    return row.status in ("sending", "sent")


def _apply(ctx: Context, row: OnlineRefund, payment: OnlinePayment, state: RefundState) -> None:
    if not _locked(ctx, row, payment):
        return
    if row.status == "sending":
        row.status, row.sent_at, row.provider_refund_id = "sent", clock.now(), state.number
        row.version += 1
        ctx.db.flush()
        _record(ctx, "payment.refund_sent", payment, row.amount, state.number)
    if state.status == "done":
        row.status, row.done_at = "done", clock.now()
        row.version += 1
        ctx.db.flush()
        _record(ctx, "payment.refunded", payment, row.amount, state.number)
    elif state.status == "refused":
        refuse(ctx, row)


def refuse(ctx: Context, row: OnlineRefund) -> None:
    """Final. The money is in the student's account again, and staff are told."""
    payment = ctx.db.get_one(OnlinePayment, row.online_payment_id)
    if not _locked(ctx, row, payment):
        return
    if row.applicant_refund_id:
        # Once the child is a student, staff set the account right. The list of problems tells them.
        if payment.student_id is None:
            fees.applicants.provider_refused(ctx, row.applicant_refund_id)
    elif payment.student_id and row.entry_id:
        reason = "The payment provider refused the refund"
        fees.undo_refund(ctx, payment.student_id, payment.school_id, row.entry_id, reason)
    row.status, row.done_at = "refused", clock.now()
    row.version += 1
    ctx.db.flush()
    number = row.provider_refund_id or payment.provider_payment_id
    _record(ctx, "payment.refund_refused", payment, row.amount, number)
    _problem(ctx, "refund_refused", payment, number, row.amount)


def dispute(ctx: Context, account: PaymentAccount, number: str) -> None:
    """A chargeback. It is entered when the bank has taken the money, and cancelled if it is won."""
    state = common.provider_of(account).read_dispute(common.keys_of(account), number)
    query = select(OnlinePayment).where(
        OnlinePayment.provider_payment_id == state.payment, OnlinePayment.account_id == account.id
    )
    payment = ctx.db.scalars(query).one_or_none()
    if payment is None:
        problems.add(ctx, account, "chargeback", number, state.amount)
        return
    student = payment.student_id
    if student is None or payment.entry_id is None:
        _problem(ctx, "chargeback", payment, number, state.amount)  # nothing of an account to undo
        return
    students.lock(ctx, [student])
    row = ctx.db.scalars(
        select(OnlineRefund).where(OnlineRefund.provider_refund_id == number)
    ).one_or_none()
    school = payment.school_id
    if state.status == "won" and row is not None and row.status == "done" and row.entry_id:
        fees.undo_refund(ctx, student, school, row.entry_id, "The school won the dispute")
        row.status = "refused"
        row.version += 1
        ctx.db.flush()
        _record(ctx, "payment.chargeback_won", payment, row.amount, number)
    if state.status != "won":
        _problem(ctx, "chargeback", payment, number, state.amount)
    if state.status != "lost" or row is not None:
        return
    reason = "Chargeback: the bank took the money back"
    taken = fees.undo_payment(ctx, student, school, payment.entry_id, state.amount, reason)
    if taken is None:
        return  # all of it had been returned before. The list tells staff
    ctx.db.add(
        OnlineRefund(
            organization_id=ctx.organization.id,
            online_payment_id=payment.id,
            kind="chargeback",
            entry_id=taken[0],
            amount=taken[1],
            status="done",
            provider_refund_id=number,
            sent_at=clock.now(),
            done_at=clock.now(),
        )
    )
    ctx.db.flush()
    _record(ctx, "payment.chargeback", payment, taken[1], number)


def _record(ctx: Context, action: str, payment: OnlinePayment, amount: int, number: str) -> None:
    common.record(
        ctx, action, payment.school_id, payment.student_id, amount=amount, provider_number=number
    )


def _problem(ctx: Context, kind: str, payment: OnlinePayment, number: str, amount: int) -> None:
    account = ctx.db.get_one(PaymentAccount, payment.account_id)
    attempt = ctx.db.get_one(PaymentAttempt, payment.attempt_id)
    problems.add(ctx, account, kind, number, amount, attempt)
