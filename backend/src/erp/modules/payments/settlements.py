"""Comparing the provider's transfers with the accounts (FR-024, research R10)."""

from collections import defaultdict
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import func, select

from erp.adapters.payments.base import Line, ProviderRefused, ProviderUnavailable
from erp.core import clock, paging
from erp.core.errors import not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.admissions import public as admissions
from erp.modules.fees import public as fees
from erp.modules.payments import common, confirming, problems
from erp.modules.payments.models import (
    OnlinePayment,
    OnlineRefund,
    PaymentAccount,
    PaymentAttempt,
    PaymentProblem,
    Settlement,
    SettlementLine,
)
from erp.modules.students import public as students

DAYS = 7
OLDEST = timedelta(days=60)  # older payments are not looked at again


def read(ctx: Context, account: PaymentAccount) -> None:
    """The transfers of the last days, again and again, because lines can arrive late."""
    provider, keys = common.provider_of(account), common.keys_of(account)
    today = academics.today(ctx)
    found = defaultdict[str, dict[tuple[str, str], Line]](dict)
    for back in range(DAYS, -1, -1):
        for line in provider.settled(keys, today - timedelta(days=back)):
            found[line.settlement][(line.kind, line.number)] = line
    for number, lines in found.items():
        _save(ctx, account, number, list(lines.values()))
    _not_settled(ctx, account)


def _save(ctx: Context, account: PaymentAccount, number: str, lines: list[Line]) -> None:
    query = select(Settlement).where(
        Settlement.account_id == account.id, Settlement.provider_settlement_id == number
    )
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        row = Settlement(
            id=uuid7(), organization_id=ctx.organization.id, account_id=account.id,
            school_id=account.school_id, provider_settlement_id=number,
            settled_on=lines[0].settled_on, payments=0, refunds=0, charges=0, tax=0, amount=0,
        )  # fmt: skip
        ctx.db.add(row)
        ctx.db.flush()
    row.bank_reference = next((n.bank_reference for n in lines if n.bank_reference), None)
    own = select(SettlementLine).where(SettlementLine.settlement_id == row.id)
    known = {(r.kind, r.provider_number): r for r in ctx.db.scalars(own)}
    for line in lines:
        kept = known.get((line.kind, line.number))
        if kept is None:
            kept = SettlementLine(
                organization_id=ctx.organization.id,
                settlement_id=row.id,
                kind=line.kind,
                provider_number=line.number,
                amount=line.amount,
                charge=line.charge,
                tax=line.tax,
            )
            ctx.db.add(kept)
            known[(line.kind, line.number)] = kept
        if kept.online_payment_id is None and kept.online_refund_id is None:
            _match(ctx, account, kept, line)
    everything = known.values()
    row.payments = sum(r.amount for r in everything if r.kind == "payment")
    row.refunds = -sum(r.amount for r in everything if r.kind == "refund")
    row.charges = sum(r.charge for r in everything)
    row.tax = sum(r.tax for r in everything)
    row.amount = sum(r.amount - r.charge - r.tax for r in everything)
    ctx.db.flush()


def _match(ctx: Context, account: PaymentAccount, row: SettlementLine, line: Line) -> None:
    if line.kind == "payment":
        attempt = _attempt(ctx, account, line)
        payment = _payment(ctx, line)
        if payment is None and attempt is not None:
            try:
                confirming.check(ctx, attempt)
            except ProviderRefused, ProviderUnavailable:
                return  # the next night
            payment = _payment(ctx, line)
        if payment is None:
            kind = "not_in_accounts" if attempt else "unknown_line"
            problems.add(ctx, account, kind, line.number, line.amount, attempt)
            return
        row.online_payment_id = payment.id
        if payment.amount != line.amount:
            attempt = ctx.db.get_one(PaymentAttempt, payment.attempt_id)
            problems.add(ctx, account, "other_amount", line.number, line.amount, attempt)
    else:
        query = select(OnlineRefund).where(OnlineRefund.provider_refund_id == line.number)
        refund = ctx.db.scalars(query).one_or_none()
        if refund is None:
            problems.add(ctx, account, "unknown_line", line.number, line.amount)
            return
        row.online_refund_id = refund.id
        if refund.amount != -line.amount:
            problems.add(ctx, account, "other_amount", line.number, line.amount)


def _payment(ctx: Context, line: Line) -> OnlinePayment | None:
    query = select(OnlinePayment).where(OnlinePayment.provider_payment_id == line.number)
    return ctx.db.scalars(query).one_or_none()


def _attempt(ctx: Context, account: PaymentAccount, line: Line) -> PaymentAttempt | None:
    """Orders made here carry the number of the attempt. Others belong to another use."""
    try:
        wanted = UUID(line.reference or "")
    except ValueError:
        return None
    query = select(PaymentAttempt).where(
        PaymentAttempt.id == wanted, PaymentAttempt.account_id == account.id
    )
    return ctx.db.scalars(query).one_or_none()


def _not_settled(ctx: Context, account: PaymentAccount) -> None:
    """In the accounts, but not transferred after a week."""
    now, row = clock.now(), OnlinePayment
    settled = select(SettlementLine.online_payment_id).where(
        SettlementLine.online_payment_id == row.id
    )
    query = select(row).where(
        row.account_id == account.id,
        row.paid_at < now - timedelta(days=DAYS),
        row.paid_at > now - OLDEST,
        ~settled.exists(),
    )
    for payment in ctx.db.scalars(query).all():
        attempt = ctx.db.get_one(PaymentAttempt, payment.attempt_id)
        number = payment.provider_payment_id
        problems.add(ctx, account, "not_settled", number, payment.amount, attempt)


def listing(ctx: Context, school_id: UUID, cursor: str | None) -> Any:
    common.require(ctx, school_id)
    query = select(Settlement).where(Settlement.school_id == school_id)
    rows, following = paging.page(ctx.db, query, Settlement.id, cursor, 50)
    return {"items": _described(ctx, rows), "next_cursor": following}


def _described(ctx: Context, rows: list[Settlement]) -> list[dict[str, Any]]:
    line, problem = SettlementLine, PaymentProblem
    counted = ctx.db.execute(
        select(line.settlement_id, func.count(problem.id.distinct()))
        .join(Settlement, Settlement.id == line.settlement_id)
        .join(
            problem,
            (problem.account_id == Settlement.account_id)
            & (problem.provider_number == line.provider_number)
            & (problem.status == "open"),
        )
        .where(line.settlement_id.in_([r.id for r in rows]))
        .group_by(line.settlement_id)
    )
    open_ = {id_: number for id_, number in counted}
    return [
        {
            "id": r.id,
            "on": r.settled_on,
            "bank_reference": r.bank_reference,
            "payments": r.payments,
            "refunds": r.refunds,
            "charges": r.charges,
            "tax": r.tax,
            "amount": r.amount,
            "problems": open_.get(r.id, 0),
        }
        for r in rows
    ]


def view(ctx: Context, settlement_id: UUID) -> Any:
    query = select(Settlement).where(Settlement.id == settlement_id)
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    common.require(ctx, row.school_id)
    own = select(SettlementLine).where(SettlementLine.settlement_id == row.id)
    lines = ctx.db.scalars(own.order_by(SettlementLine.kind.desc(), SettlementLine.id)).all()
    returned = {
        i: p
        for i, p in ctx.db.execute(
            select(OnlineRefund.id, OnlineRefund.online_payment_id).where(
                OnlineRefund.id.in_([r.online_refund_id for r in lines if r.online_refund_id])
            )
        )
    }
    of = {r.id: r.online_payment_id or returned.get(r.online_refund_id) for r in lines}  # type: ignore[arg-type]
    wanted = [i for i in of.values() if i]
    found = select(OnlinePayment).where(OnlinePayment.id.in_(wanted))
    paid = {p.id: p for p in ctx.db.scalars(found)}
    of_students = {p.student_id for p in paid.values() if p.student_id}
    names = students.at_school(ctx, of_students, row.school_id)
    applied = admissions.names(
        ctx, row.school_id, {p.application_id for p in paid.values() if p.application_id}
    )
    receipts = fees.receipts_of(ctx, [p.entry_id for p in paid.values() if p.entry_id])
    numbers = fees.applicants.numbers(
        ctx, [p.applicant_money_id for p in paid.values() if p.applicant_money_id]
    )
    result = []
    for r in lines:
        payment = paid.get(of[r.id])  # type: ignore[arg-type]
        name = receipt = None
        if payment:
            if student := names.get(payment.student_id):  # type: ignore[arg-type]
                name = student.name
            elif payment.application_id in applied:
                name = applied[payment.application_id][0]
            if found_receipt := receipts.get(payment.entry_id):  # type: ignore[arg-type]
                receipt = found_receipt[1]
            elif payment.applicant_money_id:
                receipt = numbers.get(payment.applicant_money_id)
        result.append(
            {
                "kind": r.kind,
                "provider_number": r.provider_number,
                "amount": r.amount,
                "charge": r.charge,
                "tax": r.tax,
                "student_id": payment.student_id if payment else None,
                "full_name": name,
                "receipt_number": receipt,
                "matched": payment is not None,
            }
        )
    return {"settlement": _described(ctx, [row])[0], "lines": result}
