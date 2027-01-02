"""Online payments as staff see them (Story 5)."""

from datetime import date, datetime, time, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import func, select

from erp.adapters.payments.base import ProviderRefused, ProviderUnavailable
from erp.core import paging
from erp.core.errors import AppError, not_found
from erp.core.request_context import Context
from erp.modules.admissions import public as admissions
from erp.modules.fees import public as fees
from erp.modules.payments import common, confirming
from erp.modules.payments.models import (
    OnlinePayment,
    OnlineRefund,
    PaymentAttempt,
    Settlement,
    SettlementLine,
)
from erp.modules.students import public as students


def listing(
    ctx: Context, school_id: UUID, status: str | None, first_day: date | None,
    last_day: date | None, student_id: UUID | None, cursor: str | None,
) -> Any:  # fmt: skip
    common.require(ctx, school_id)
    row, zone = PaymentAttempt, ZoneInfo(ctx.organization.time_zone)
    query = select(row).where(row.school_id == school_id)
    if status:
        query = query.where(row.status == status)
    if student_id:
        query = query.where(row.student_id == student_id)
    if first_day:
        query = query.where(row.started_at >= datetime.combine(first_day, time(), zone))
    if last_day:
        end = datetime.combine(last_day + timedelta(days=1), time(), zone)
        query = query.where(row.started_at < end)
    rows, following = paging.page(ctx.db, query, row.id, cursor, 50)
    return {"items": _described(ctx, school_id, rows), "next_cursor": following}


def _described(ctx: Context, school_id: UUID, rows: list[PaymentAttempt]) -> list[dict[str, Any]]:
    """One line for each payment, or for the attempt if nothing was paid."""
    row = OnlinePayment
    own = select(row).where(row.attempt_id.in_([a.id for a in rows])).order_by(row.id)
    paid: dict[UUID, list[OnlinePayment]] = {}
    for p in ctx.db.scalars(own):
        paid.setdefault(p.attempt_id, []).append(p)
    everything = [p for group in paid.values() for p in group]
    ids = [p.id for p in everything]
    names = students.at_school(ctx, {a.student_id for a in rows if a.student_id}, school_id)
    places = students.place_of(ctx, list(names.values()))
    applied = admissions.names(ctx, school_id, {a.application_id for a in rows if a.application_id})
    receipts = fees.receipts_of(ctx, [p.entry_id for p in everything if p.entry_id])
    of_money = [p.applicant_money_id for p in everything if p.applicant_money_id]
    numbers = fees.applicants.numbers(ctx, of_money)
    refund, line = OnlineRefund, SettlementLine
    gone = {
        i: int(amount)
        for i, amount in ctx.db.execute(
            select(refund.online_payment_id, func.sum(refund.amount))
            .where(refund.online_payment_id.in_(ids), refund.status != "refused")
            .group_by(refund.online_payment_id)
        )
    }
    settled = {
        i: on
        for i, on in ctx.db.execute(
            select(line.online_payment_id, Settlement.settled_on)
            .join(Settlement, Settlement.id == line.settlement_id)
            .where(line.online_payment_id.in_(ids))
        )
    }
    result = []
    for a in rows:
        place = places.get(a.student_id) if a.student_id else None
        student = names.get(a.student_id) if a.student_id else None
        name, class_name = applied.get(a.application_id, ("", "")) if a.application_id else ("", "")
        for p in paid.get(a.id) or [None]:  # type: ignore[list-item]
            receipt = receipts.get(p.entry_id) if p and p.entry_id else None
            number = numbers.get(p.applicant_money_id) if p and p.applicant_money_id else None
            result.append(
                {
                    "id": p.id if p else a.id,
                    "attempt_id": a.id,
                    "student_id": a.student_id,
                    "full_name": student.name if student else name,
                    "class_name": place.label if place else class_name or None,
                    "amount": p.amount if p else a.amount,
                    "status": a.status,
                    "way": p.way if p else None,
                    "started_at": a.started_at,
                    "paid_at": p.paid_at if p else None,
                    "confirmed_at": p.confirmed_at if p else None,
                    "provider_number": p.provider_payment_id if p else None,
                    "receipt_id": receipt[0] if receipt else None,
                    "receipt_number": receipt[1] if receipt else number,
                    "refunded": gone.get(p.id, 0) if p else 0,
                    "settled_on": settled.get(p.id) if p else None,
                }
            )
    return result


def check(ctx: Context, attempt_id: UUID) -> Any:
    """Staff ask the provider now, for example while a parent stands at the office."""
    query = select(PaymentAttempt).where(PaymentAttempt.id == attempt_id)
    attempt = ctx.db.scalars(query).one_or_none()
    if attempt is None:
        raise not_found()
    common.require(ctx, attempt.school_id)
    try:
        confirming.check(ctx, attempt)
    except ProviderRefused, ProviderUnavailable:
        raise AppError(503, "provider_unavailable") from None
    return _described(ctx, attempt.school_id, [attempt])[0]
