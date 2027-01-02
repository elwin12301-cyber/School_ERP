"""What the portal and payments may use of fees (feature 007, research R3 and R8).

Families see what is due, what was paid and the receipts. They do not see who paid, or the number of
a cheque or transfer, because parents may live apart. They do not see notes of staff either.
"""

from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import select

from erp.core.errors import not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.fees import (
    accounts,
    applicants,
    collecting,
    ledger,
    library,
    receipt_file,
    transport,
)
from erp.modules.fees.ledger import PROVIDER
from erp.modules.fees.models import Receipt
from erp.modules.fees.online import (
    Online,
    enter,
    open_dues,
    receipts_of,
    register,
    undo_payment,
    undo_refund,
)
from erp.modules.students import public as students
from erp.modules.students.public import Child

__all__ = [
    "PROVIDER",
    "Online",
    "account_of",
    "applicants",
    "due_students",
    "enter",
    "library",
    "open_dues",
    "receipt",
    "receipt_as_file",
    "receipts_of",
    "register",
    "transport",
    "undo_payment",
    "undo_refund",
]

HIDDEN = ("student_id", "payer", "reference", "cancel_reason", "copies", "cancelled")


def account_of(ctx: Context, child: Child) -> dict[str, Any]:
    """Dues, advance and receipts. The figures are those that staff see."""
    account = accounts.load(ctx, [child.seen])[child.student_id]
    names, now = accounts.Names(ctx, [account]), academics.today(ctx)
    several = len({d.entry.year_id for d in account.dues if d.entry.year_id}) > 1
    dues: list[dict[str, Any]] = []
    for d in account.dues:
        entry, due_on = d.entry, d.entry.due_on or d.entry.on
        parts = [names.head(entry), names.instalments.get(entry.instalment_id)]
        parts += [names.years.get(entry.year_id)] if several else []
        dues.append(
            {
                "id": entry.id,
                "name": ", ".join(p for p in parts if p),
                "due_on": due_on,
                "amount": entry.amount,
                "concession": d.concession,
                "paid": d.paid,
                "open": d.left,
                "overdue": d.left > 0 and due_on < now,
            }
        )
    gone = account.reversed_ids
    payments = {e.id: e for e in account.entries if e.kind == "payment"}
    rows = ctx.db.scalars(
        select(Receipt).where(Receipt.payment_id.in_(payments)).order_by(Receipt.position.desc())
    )
    receipts = [
        {
            "id": r.id,
            "number": r.number,
            "on": payments[r.payment_id].received_on or payments[r.payment_id].on,
            "amount": r.content["amount"],
            "method": payments[r.payment_id].method,
            "cancelled": r.payment_id in gone,
        }
        for r in rows
    ]
    return {
        "dues": dues,
        "open": sum(d["open"] for d in dues),
        "advance": account.advance,
        "receipts": receipts,
    }


def _find(ctx: Context, child: Child, receipt_id: UUID) -> Receipt:
    query = select(Receipt).where(
        Receipt.id == receipt_id,
        Receipt.student_id == child.student_id,
        Receipt.school_id == child.school_id,
    )
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    return row


def receipt(ctx: Context, child: Child, receipt_id: UUID) -> dict[str, Any]:
    row = _find(ctx, child, receipt_id)
    found = collecting.describe(ctx, row)
    return {
        "id": found.pop("id"),
        "number": found["number"],
        "cancelled": found["cancelled"],
        "content": {k: v for k, v in found.items() if k not in HIDDEN},
    }


def receipt_as_file(ctx: Context, child: Child, receipt_id: UUID) -> bytes:
    """Made each time, because a receipt can be cancelled later."""
    found = receipt(ctx, child, receipt_id)
    data = receipt_file.make(found["content"], cancelled=found["cancelled"])
    new = {"receipt": found["number"]}
    students.record(ctx, child.seen, "receipt.downloaded", new=new)
    return data


def due_students(ctx: Context, school_id: UUID, on: date) -> set[UUID]:
    """Students with something that fell or falls due on that day and is not settled."""
    owing = set(ledger.balances(ctx, school_id))
    seen = students.at_school(ctx, owing, school_id)
    return {
        student
        for student, account in accounts.load(ctx, list(seen.values())).items()
        if any((d.entry.due_on or d.entry.on) == on and d.left > 0 for d in account.dues)
    }
