"""Money that a payment provider confirmed, and money that it returns (feature 007, R8 and R9).

Only the payments module calls this, after it has asked the provider. The same rules apply as at the
office: one series of receipts, entries that never change, and the money is an advance if nothing
is due any more.
"""

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID, uuid7

from sqlalchemy import select

from erp.core.errors import conflict
from erp.core.request_context import Context
from erp.modules.fees import accounts, collecting, ledger
from erp.modules.fees.ledger import Account
from erp.modules.fees.models import FeeEntry, Receipt
from erp.modules.students import public as students
from erp.modules.students.public import Child, Seen


class Online(Protocol):
    """What the payments module does for fees. Fees do not know it (constitution, principle VII)."""

    def refund(
        self, ctx: Context, request_id: UUID, payment_id: UUID, refund_id: UUID, amount: int
    ) -> None:
        """Send approved money back. Saved together with the entry, so that none is forgotten."""

    def refund_applicant(self, ctx: Context, money_id: UUID, refund_id: UUID, amount: int) -> None:
        """The same for money of a child who is not a student."""

    def carried(self, ctx: Context, money_id: UUID, student_id: UUID, entry_id: UUID) -> None:
        """The money of an applicant is now an entry in a student's account."""


_online: list[Online] = []


def register(online: Online) -> None:
    _online[:] = [online]


def send_back(ctx: Context, request_id: UUID, payment: FeeEntry, refund: FeeEntry) -> None:
    ctx.db.flush()
    _online[0].refund(ctx, request_id, payment.id, refund.id, refund.amount)


def send_back_applicant(ctx: Context, money_id: UUID, refund_id: UUID, amount: int) -> None:
    ctx.db.flush()
    _online[0].refund_applicant(ctx, money_id, refund_id, amount)


def note_carried(ctx: Context, money_id: UUID, student_id: UUID, entry_id: UUID) -> None:
    ctx.db.flush()
    _online[0].carried(ctx, money_id, student_id, entry_id)


@dataclass(frozen=True)
class Entered:
    entry_id: UUID
    receipt_id: UUID
    number: str
    balance: int


def open_dues(ctx: Context, child: Child) -> list[tuple[UUID, int]]:
    """Dues of a child that are not settled, oldest first, with what is left of each."""
    account = accounts.load(ctx, [child.seen])[child.student_id]
    return [(d.entry.id, d.left) for d in account.dues if d.left > 0]


def _account(ctx: Context, student_id: UUID, school_id: UUID) -> tuple[Seen, Account]:
    """An account for work without a person. Holds the lock of the student until the end."""
    students.lock(ctx, [student_id])
    seen = students.at_school(ctx, [student_id], school_id)[student_id]
    return seen, accounts.load(ctx, [seen])[student_id]


def enter(
    ctx: Context, student_id: UUID, school_id: UUID, amount: int,
    wanted: Sequence[tuple[UUID, int]], paid_at: datetime, reference: str,
) -> Entered:  # fmt: skip
    """A confirmed payment. It pays the chosen dues as far as they are open. The rest is kept."""
    seen, account = _account(ctx, student_id, school_id)
    money = ledger.add(
        ctx, account, "payment", -amount, method="online", reference=reference, paid_at=paid_at
    )
    left = {d.entry.id: d.left for d in account.dues}
    chosen, free = [], amount
    for target, part in wanted:
        part = min(part, left.get(target, 0), free)
        if part > 0:
            chosen.append((target, part))
            free -= part
    used = ledger.settle(ctx, account, money, chosen)
    receipt = collecting.give_receipt(
        ctx, seen, account, money, used, uuid7(), collected_by="Paid online"
    )
    ledger.save(ctx, [account])
    return Entered(money.id, receipt.id, receipt.number, account.balance)


def undo_payment(
    ctx: Context, student_id: UUID, school_id: UUID, payment_id: UUID, amount: int, reason: str
) -> tuple[UUID, int] | None:
    """A chargeback: the entry and its amount, which is never more than is left of the payment."""
    _, account = _account(ctx, student_id, school_id)
    payment = _payment(account, payment_id)
    amount = min(amount, ledger.not_returned(account, payment))
    if amount <= 0:
        return None
    row = ledger.charge_back(ctx, account, payment, amount, reason=reason)
    ledger.save(ctx, [account])
    return row.id, amount


def undo_refund(
    ctx: Context, student_id: UUID, school_id: UUID, refund_id: UUID, reason: str
) -> None:
    """Money that did not go back after all."""
    _, account = _account(ctx, student_id, school_id)
    row = account.entry(refund_id)
    if row is None or row.kind != "refund" or row.method != "online":
        raise conflict("status_conflict")
    ledger.undo_return(ctx, account, row, reason=reason)
    ledger.save(ctx, [account])


def _payment(account: Account, payment_id: UUID | None) -> FeeEntry:
    row = account.entry(payment_id) if payment_id else None
    if row is None or row.kind != "payment" or row.method != "online":
        raise conflict("status_conflict")
    return row


def receipts_of(ctx: Context, payment_ids: Collection[UUID]) -> dict[UUID, tuple[UUID, str]]:
    """The receipt of each payment entry, as its identifier and number."""
    rows = select(Receipt.payment_id, Receipt.id, Receipt.number).where(
        Receipt.payment_id.in_(payment_ids)
    )
    return {entry: (id_, number) for entry, id_, number in ctx.db.execute(rows)}
