"""The day of a collector (Story 7, research R10)."""

from collections import Counter
from datetime import date
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import select, text

from erp.core import clock
from erp.core.errors import AppError, conflict, invalid
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.audit.public import Event
from erp.modules.fees import accounts, applicants
from erp.modules.fees import schemas as s
from erp.modules.fees.models import DayClosing, FeeEntry

METHODS = ("cash", "cheque", "upi", "card_machine", "bank_transfer")


def _totals(ctx: Context, school_id: UUID, on: date) -> dict[str, Any]:
    """Money that the person took in and gave out on a day.

    A receipt cancelled on the same day counts as never given. One of an earlier day does not
    change today's cash, because that money was missing on the earlier day.
    """
    row = FeeEntry
    rows = ctx.db.scalars(
        select(row).where(
            row.school_id == school_id,
            row.collector_id == ctx.user.id,
            row.on == on,
            row.kind.in_(("payment", "refund")),
            row.carried.is_(False),
        )
    ).all()
    undone = set(
        ctx.db.scalars(
            select(row.reverses_id).where(row.reverses_id.in_([r.id for r in rows]), row.on == on)
        )
    )
    receipts, money = Counter[str](), Counter[str]()
    refunds, cash = 0, 0
    for r in rows:
        if r.id in undone:
            continue
        if r.kind == "payment":
            receipts[str(r.method)] += 1
            money[str(r.method)] -= r.amount
        else:
            refunds += r.amount
        if r.method == "cash":
            cash -= r.amount
    for method, amount in applicants.taken(ctx, school_id, on, ctx.user.id):
        receipts[method] += 1
        money[method] += amount
        if method == "cash":
            cash += amount
    for method, amount in applicants.given_back(ctx, school_id, on, ctx.user.id):
        refunds += amount
        if method == "cash":
            cash -= amount
    return {
        "totals": [
            {"method": m, "receipts": receipts[m], "amount": money[m]}
            for m in METHODS
            if receipts[m]
        ],
        "cancelled": len(undone),
        "refunds": refunds,
        "expected_cash": cash,
    }


def _closing(ctx: Context, school_id: UUID, on: date) -> DayClosing | None:
    query = select(DayClosing).where(
        DayClosing.school_id == school_id,
        DayClosing.recorded_by == ctx.user.id,
        DayClosing.on == on,
    )
    return ctx.db.scalars(query).one_or_none()


def view(ctx: Context, school_id: UUID, on: date | None = None) -> Any:
    accounts.require_school(ctx, school_id, "fee.collect")
    on = on or academics.today(ctx)
    closed = _closing(ctx, school_id, on)
    # A closed day shows what was counted then, whatever happened later.
    totals = closed.expected if closed else _totals(ctx, school_id, on)
    return {
        "on": on,
        "closed": closed is not None,
        **totals,
        "counted_cash": closed.counted_cash if closed else None,
        "difference": closed.counted_cash - closed.expected_cash if closed else None,
        "note": closed.note if closed else None,
    }


def close(ctx: Context, school_id: UUID, body: s.CloseDay) -> Any:
    accounts.require_school(ctx, school_id, "fee.collect")
    if school_id not in ctx.grants.hierarchy.active_schools:
        raise conflict("school_suspended")
    if body.on > academics.today(ctx):
        raise invalid("on", "in_future")
    # Waits for payments being saved, and stops new ones until the day is closed.
    ctx.db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"),
        {"k": f"fee-day:{school_id}:{ctx.user.id}"},
    )
    if _closing(ctx, school_id, body.on):
        raise conflict("day_closed")
    totals = _totals(ctx, school_id, body.on)
    if totals["expected_cash"] != body.expected_cash:
        raise conflict("balance_changed")
    if body.counted_cash != body.expected_cash and not body.note:
        raise AppError(422, "reason_required", fields={"note": "required"})
    row = DayClosing(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=school_id,
        on=body.on,
        expected=totals,
        expected_cash=body.expected_cash,
        counted_cash=body.counted_cash,
        note=body.note,
        recorded_by=ctx.user.id,
        recorded_at=clock.now(),
    )
    ctx.db.add(row)
    ctx.db.flush()
    new = body.model_dump()
    ctx.record(Event("fee_day.closed", "success", "school", school_id, school_id, new=new))
    return view(ctx, school_id, body.on)
