"""Collections of a period (Story 7). Every total comes from the entries themselves."""

from collections import defaultdict
from datetime import date, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, select

from erp.adapters import spreadsheet
from erp.core.errors import invalid
from erp.core.request_context import Context
from erp.modules.audit.public import Event
from erp.modules.fees import accounts
from erp.modules.fees.models import FeeEntry, Receipt
from erp.modules.identity import public as identity

LONGEST = timedelta(days=400)


def _check(ctx: Context, school_id: UUID, first: date, last: date, campus: UUID | None, code: str) -> list[UUID]:  # fmt: skip  # noqa: E501
    accounts.require_school(ctx, school_id, code)
    if last < first or last - first > LONGEST:
        raise invalid("to", "outside_dates")
    allowed = accounts.campuses(ctx, school_id, code)
    if campus is None:
        return allowed
    if campus not in allowed:
        raise invalid("campus_id", "unknown")
    return [campus]


def _payments(
    ctx: Context, school_id: UUID, first: date, last: date, campuses: list[UUID]
) -> list[tuple[FeeEntry, Receipt]]:
    """Receipts given in the period and not cancelled within it."""
    row = FeeEntry
    rows = ctx.db.execute(
        select(row, Receipt)
        .join(Receipt, Receipt.payment_id == row.id)
        .where(
            row.school_id == school_id,
            row.kind == "payment",
            row.on.between(first, last),
            row.campus_id.in_(campuses),
        )
        .order_by(Receipt.position)
    ).all()
    return [(entry, receipt) for entry, receipt in rows]


def _sum(ctx: Context, school_id: UUID, first: date, last: date, campuses: list[UUID], *conditions: Any) -> int:  # fmt: skip  # noqa: E501
    row = FeeEntry
    query = select(func.sum(row.amount)).where(
        row.school_id == school_id,
        row.on.between(first, last),
        row.campus_id.in_(campuses),
        *conditions,
    )
    return int(ctx.db.scalar(query) or 0)


def view(
    ctx: Context, school_id: UUID, from_: date, to: date, group: str, campus_id: UUID | None = None
) -> Any:
    campuses = _check(ctx, school_id, from_, to, campus_id, "fee.view")
    rows = _payments(ctx, school_id, from_, to, campuses)
    period = (ctx, school_id, from_, to, campuses)
    paid = select(FeeEntry.id).where(FeeEntry.kind == "payment")
    conceded = select(FeeEntry.id).where(FeeEntry.kind == "concession")
    reversal = FeeEntry.kind == "reversal"
    collected = -sum(e.amount for e, _ in rows)
    returned = _sum(*period, FeeEntry.kind == "refund")
    returned += _sum(*period, reversal, FeeEntry.reverses_id.in_(paid))
    concessions = -_sum(*period, FeeEntry.kind == "concession")
    concessions -= _sum(*period, reversal, FeeEntry.reverses_id.in_(conceded))
    return {
        "from": from_,
        "to": to,
        "group": group,
        "rows": _grouped(ctx, group, rows),
        "collected": collected,
        "returned": returned,
        "concessions": concessions,
        "late_fees_left_out": sum(r.late_left_out for _, r in rows),
        "net": collected - returned,
    }


def _grouped(
    ctx: Context, group: str, rows: list[tuple[FeeEntry, Receipt]]
) -> list[dict[str, Any]]:
    """What was collected, with the number of receipts. The rows always add up to the total."""
    amounts: dict[str, int] = defaultdict(int)
    receipts: dict[str, set[UUID]] = defaultdict(set)

    def add(label: str, receipt: Receipt, amount: int) -> None:
        amounts[label] += amount
        receipts[label].add(receipt.id)

    names = {}
    if group == "collector":
        found = identity.get_users(ctx.db, {r.recorded_by for _, r in rows if r.recorded_by})
        names = {i: u.full_name for i, u in found.items()}
    for entry, receipt in rows:
        content = receipt.content
        if group == "fee_head":
            for line in content["lines"]:
                add(line["fee_head"], receipt, line["amount"])
            if content["advance"]:
                add("Advance", receipt, content["advance"])
            continue
        label = {
            "day": str(entry.on),
            "method": str(entry.method),
            "class": content["class_name"] or "-",
            "collector": names.get(receipt.recorded_by, "") if receipt.recorded_by else "Online",
        }[group]
        add(label, receipt, -entry.amount)
    return [
        {"label": label, "receipts": len(receipts[label]), "amount": amounts[label]}
        for label in sorted(amounts)
    ]


def download(
    ctx: Context, school_id: UUID, from_: date, to: date, campus_id: UUID | None = None
) -> bytes:
    campuses = _check(ctx, school_id, from_, to, campus_id, "fee.export")
    ctx.require_confirmation()
    rows = _payments(ctx, school_id, from_, to, campuses)
    undone = set(
        ctx.db.scalars(
            select(FeeEntry.reverses_id).where(FeeEntry.reverses_id.in_([e.id for e, _ in rows]))
        )
    )
    table = [
        [
            r.number,
            e.on,
            r.content["full_name"],
            r.content["admission_number"],
            r.content["class_name"],
            r.content["section_name"],
            e.method,
            e.reference,
            -e.amount / 100,
            ", ".join(line["fee_head"] for line in r.content["lines"]),
            r.content["collected_by"],
            "Cancelled" if e.id in undone else None,
        ]
        for e, r in rows
    ]
    headings = ["Receipt", "Date", "Name", "Admission number", "Class", "Section", "Method"]
    headings += ["Reference", "Amount", "For", "Collected by", "Status"]
    found = view(ctx, school_id, from_, to, "method", campus_id)
    notes = [
        ["From", from_],
        ["To", to],
        ["Collected", found["collected"] / 100],
        ["Returned and cancelled", found["returned"] / 100],
        ["Net", found["net"] / 100],
        ["Concessions", found["concessions"] / 100],
        *([r["label"], r["amount"] / 100] for r in found["rows"]),
    ]
    new = {"kind": "receipts", "from": from_, "to": to, "rows": len(table)}
    ctx.record(
        Event("fee_list.downloaded", "success", "school", school_id, school_id, campus_id, new=new)
    )
    return spreadsheet.write("Receipts", headings, table, ("Totals", notes))
