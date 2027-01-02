"""Recording money and giving receipts (Story 3, research R4 to R6)."""

from datetime import timedelta
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import func, select, text

from erp.core import clock, idempotency
from erp.core.errors import AppError, conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.fees import accounts, ledger, setup
from erp.modules.fees import schemas as s
from erp.modules.fees.ledger import Account, Due
from erp.modules.fees.models import ChequeResult, DayClosing, FeeEntry, Receipt, ReceiptPrint
from erp.modules.fees.rules import in_words
from erp.modules.students import public as students
from erp.modules.students.public import Seen

OLDEST = timedelta(days=366)


def require_open_day(ctx: Context, school_id: UUID, user_id: UUID) -> None:
    """Nothing can be added to a day that its collector has closed (R10)."""
    ctx.db.execute(
        text("SELECT pg_advisory_xact_lock_shared(hashtextextended(:k, 0))"),
        {"k": f"fee-day:{school_id}:{user_id}"},
    )
    closed = select(DayClosing.id).where(
        DayClosing.school_id == school_id,
        DayClosing.recorded_by == user_id,
        DayClosing.on == academics.today(ctx),
    )
    if ctx.db.scalar(closed):
        raise conflict("day_closed")


def collect(ctx: Context, key: str, body: s.Collect) -> Any:
    """Money for one or several students of a school, with a receipt for each."""
    asked = body.model_dump(mode="json")
    if batch := idempotency.previous(ctx.db, "collectFees", key, asked):
        rows = ctx.db.scalars(select(Receipt).where(Receipt.batch_id == batch))
        return [describe(ctx, r) for r in sorted(rows, key=lambda r: r.position)]
    now = academics.today(ctx)
    if body.received_on > now:
        raise invalid("received_on", "in_future")
    if body.received_on < now - OLDEST:
        raise invalid("received_on", "too_early")
    if body.method != "cash" and not body.reference:
        raise invalid("reference", "required")
    ids = [p.student_id for p in body.payments]
    if len(set(ids)) != len(ids):
        raise invalid("payments", "listed_twice")
    found = {i: accounts.see(ctx, i) for i in sorted(ids)}
    schools = {seen.admission.school_id for seen in found.values()}
    if len(schools) > 1:
        raise invalid("payments", "same_school_only")
    (school_id,) = schools
    require_open_day(ctx, school_id, ctx.user.id)
    batch, receipts = uuid7(), []
    work = {i: accounts.change(ctx, i, "fee.collect") for i in found}
    for payment in body.payments:
        seen, account = work[payment.student_id]
        joined = seen.admission.joined_on
        if body.received_on < joined <= now:
            raise invalid("received_on", "before_joining")
        if account.balance != payment.balance_seen:
            raise conflict("balance_changed", item=seen.name)
        receipts.append(_pay(ctx, seen, account, payment, body, batch))
    ledger.save(ctx, [account for _, account in work.values()])
    idempotency.remember(ctx.db, "collectFees", key, asked, batch)
    return [describe(ctx, r) for r in receipts]


def _pay(
    ctx: Context, seen: Seen, account: Account, wanted: s.StudentPayment, body: s.Collect,
    batch: UUID,
) -> Receipt:  # fmt: skip
    chosen = [(a.charge_id, a.amount) for a in wanted.allocations or ()] or None
    late, left_out = _late_fees(ctx, account, wanted, chosen)
    money = ledger.add(
        ctx,
        account,
        "payment",
        -wanted.amount,
        method=body.method,
        reference=body.reference,
        instrument_date=body.instrument_date,
        bank=body.bank,
        payer=body.payer,
        received_on=body.received_on,
        collector_id=ctx.user.id,
    )
    used = ledger.settle(ctx, account, money, [*late, *chosen]) if chosen else []
    if chosen is None:
        used = ledger.settle(ctx, account, money, late) if late else []
        used += ledger.settle(ctx, account, money, None)
    receipt = give_receipt(ctx, seen, account, money, used, batch, ctx.user.full_name)
    receipt.late_left_out, receipt.late_reason = left_out, wanted.late_fee_left_out
    ctx.db.flush()
    new: dict[str, Any] = {
        "amount": wanted.amount,
        "method": body.method,
        "receipt": receipt.number,
        "balance": account.balance,
    }
    if left_out:
        new |= {"late_left_out": left_out, "late_reason": wanted.late_fee_left_out}
    students.record(ctx, seen, "fee.collected", new=new)
    return receipt


def give_receipt(
    ctx: Context, seen: Seen, account: Account, money: FeeEntry, used: list[tuple[Due, int]],
    batch: UUID, collected_by: str,
) -> Receipt:  # fmt: skip
    """The receipt of a payment, with what it was used for."""
    ctx.db.flush()
    names = accounts.Names(ctx, [account])
    place = students.place_of(ctx, [seen]).get(seen.student.id)
    free = sum(left for e, left in account.advances if e.id == money.id)
    content = {
        "school_name": ctx.grants.hierarchy.school_names[account.school_id],
        "full_name": seen.name,
        "admission_number": seen.admission.number,
        "class_name": place.class_name if place else None,
        "section_name": place.name if place else None,
        "lines": [
            {
                "fee_head": names.head(d.entry),
                "instalment": names.instalments.get(d.entry.instalment_id),
                "amount": amount,
            }
            for d, amount in used
        ],
        "advance": free,
        "amount": -money.amount,
        "balance_after": account.balance,
        "collected_by": collected_by,
    }
    return _receipt(ctx, account, money, batch, content)


def _late_fees(
    ctx: Context, account: Account, wanted: s.StudentPayment, chosen: list[tuple[UUID, int]] | None
) -> tuple[list[tuple[UUID, int]], int]:
    """Charge the late fees that staff accepted. What they leave out needs a reason (R9)."""
    suggested = accounts.late_fees(ctx, account)
    accepted = {a.charge_id: a.amount for a in wanted.late_fees or ()}
    if any(amount > suggested.get(i, 0) for i, amount in accepted.items()):
        raise invalid("late_fees", "unknown")
    if chosen is not None:
        settled = {i for i, _ in chosen}
    else:
        settled, money = set(), wanted.amount - sum(accepted.values())
        for due in account.dues:
            if money > 0 and due.left > 0:
                settled.add(due.entry.id)
                money -= due.left
    left_out = sum(fee - accepted.get(i, 0) for i, fee in suggested.items() if i in settled)
    if left_out and not wanted.late_fee_left_out:
        raise AppError(422, "reason_required", fields={"late_fee_left_out": "required"})
    result = []
    for charge_id, amount in accepted.items():
        charge = account.entry(charge_id)
        assert charge is not None  # noqa: S101  it was suggested
        entry = ledger.add(
            ctx,
            account,
            "late_fee",
            amount,
            charge_id=charge_id,
            due_on=charge.due_on,
            fee_head_id=charge.fee_head_id,
            year_id=charge.year_id,
            class_id=charge.class_id,
        )
        result.append((entry.id, amount))
    return result, left_out


def next_number(ctx: Context, school_id: UUID) -> tuple[int, str]:
    """The next number, taken with the payment so that the series has no gaps (R5)."""
    ctx.db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"),
        {"k": f"fee-receipts:{school_id}"},
    )
    row = accounts.settings(ctx, school_id)
    if row.version:
        ctx.db.refresh(row)
    else:
        ctx.db.add(row)
    position = row.next_receipt
    row.next_receipt += 1
    return position, setup.number(row, position)


def _receipt(
    ctx: Context, account: Account, money: FeeEntry, batch: UUID, content: dict[str, Any]
) -> Receipt:
    """The receipt row of a payment in a student's account."""
    position, number = next_number(ctx, account.school_id)
    receipt = Receipt(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=account.school_id,
        student_id=account.student_id,
        payment_id=money.id,
        batch_id=batch,
        position=position,
        number=number,
        content=content,
        late_left_out=0,
        recorded_by=money.recorded_by,
        from_provider=money.from_provider,
        recorded_at=clock.now(),
    )
    ctx.db.add(receipt)
    return receipt


def describe(ctx: Context, row: Receipt) -> dict[str, Any]:
    money = ctx.db.get_one(FeeEntry, row.payment_id)
    undone = ctx.db.scalars(
        select(FeeEntry).where(FeeEntry.reverses_id == row.payment_id)
    ).one_or_none()
    copies = select(func.count()).where(ReceiptPrint.receipt_id == row.id)
    return {
        **row.content,
        "id": row.id,
        "number": row.number,
        "student_id": row.student_id,
        "received_on": money.received_on or money.on,
        "method": money.method,
        "reference": money.reference,
        "payer": money.payer,
        "amount_in_words": in_words(row.content["amount"]),
        "cancelled": undone is not None,
        "cancel_reason": undone.reason if undone else None,
        "copies": ctx.db.scalar(copies) or 0,
    }


def _find(ctx: Context, receipt_id: UUID) -> tuple[Seen, Receipt]:
    row = ctx.db.scalars(select(Receipt).where(Receipt.id == receipt_id)).one_or_none()
    if row is None:
        raise not_found()
    seen = accounts.see(ctx, row.student_id)
    if seen.admission.school_id != row.school_id:
        raise not_found()
    return seen, row


def view(ctx: Context, receipt_id: UUID) -> Any:
    return describe(ctx, _find(ctx, receipt_id)[1])


def print_(ctx: Context, receipt_id: UUID) -> Any:
    """Everything after the first printing is a copy."""
    seen, row = _find(ctx, receipt_id)
    students.lock(ctx, [row.student_id])
    ctx.db.add(
        ReceiptPrint(
            id=uuid7(),
            organization_id=ctx.organization.id,
            receipt_id=row.id,
            recorded_by=ctx.user.id,
        )
    )
    ctx.db.flush()
    result = describe(ctx, row)
    new = {"receipt": row.number, "copies": result["copies"]}
    students.record(ctx, seen, "fee.receipt_printed", new=new)
    return result


def use_advance(ctx: Context, student_id: UUID, key: str, body: s.UseAdvance) -> Any:
    seen, account = accounts.change(ctx, student_id, "fee.collect")
    asked = {"student": str(student_id), **body.model_dump(mode="json")}
    if not idempotency.previous(ctx.db, "useAdvance", key, asked):
        chosen = [(a.charge_id, a.amount) for a in body.allocations or ()] or None
        ledger.use_advance(ctx, account, body.amount, chosen)
        ledger.save(ctx, [account])
        idempotency.remember(ctx.db, "useAdvance", key, asked, student_id)
        new = {"amount": body.amount, "balance": account.balance}
        students.record(ctx, seen, "fee.advance_used", new=new)
    return accounts.describe(ctx, seen, account)


def cheque(ctx: Context, entry_id: UUID, body: s.ChequeResult) -> Any:
    """What the bank did with a cheque. A returned one needs no approval (R7)."""
    row = ctx.db.scalars(select(FeeEntry).where(FeeEntry.id == entry_id)).one_or_none()
    if row is None or row.kind != "payment":
        raise not_found()
    if accounts.see(ctx, row.student_id).admission.school_id != row.school_id:
        raise not_found()
    seen, account = accounts.change(ctx, row.student_id, "fee.collect")
    money = account.entry(entry_id)
    if money is None or money.method != "cheque":
        raise conflict("status_conflict")
    if entry_id in account.reversed_ids:
        raise conflict("already_decided")
    if body.on > academics.today(ctx) or body.on < (money.received_on or money.on):
        raise invalid("on", "outside_dates")
    ctx.db.add(
        ChequeResult(
            organization_id=ctx.organization.id,
            payment_id=entry_id,
            result=body.result,
            on=body.on,
            note=body.note,
            recorded_by=ctx.user.id,
        )
    )
    ctx.db.flush()
    if body.result == "returned":
        reason = body.note or "Cheque returned by the bank"
        ledger.reverse(ctx, account, money, reason=reason)
        fine = accounts.settings(ctx, account.school_id).cheque_return_charge
        if body.charge_return and fine:
            ledger.charge(ctx, account, fine, academics.today(ctx), reason=reason)
    ledger.save(ctx, [account])
    new = {"amount": -money.amount, "balance": account.balance, "note": body.note}
    action = "fee.cheque_cleared" if body.result == "cleared" else "fee.cheque_returned"
    students.record(ctx, seen, action, new=new)
    return accounts.describe(ctx, seen, account)
