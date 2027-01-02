"""Money of applicants: fees taken before a child is a student (admissions, research R4).

Receipts take their number from the school's one series. Money counts in the day of the person who
took it. At admission the admission fee moves into the student's account, marked as carried over,
so that it is counted once.
"""

from collections.abc import Collection
from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import select

from erp.core import clock
from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.fees import collecting, ledger, online
from erp.modules.fees.models import ApplicantMoney, ApplicantRefund, Receipt
from erp.modules.fees.rules import in_words
from erp.modules.identity import public as identity

HELD = ("waiting", "approved")  # a refund that is asked or given takes away from what can be asked


@dataclass(frozen=True)
class Applicant:
    """What a receipt says about the child."""

    application_id: UUID
    school_id: UUID
    campus_id: UUID
    number: str
    full_name: str
    class_name: str


def take(
    ctx: Context,
    who: Applicant,
    kind: str,
    fee_name: str,
    amount: int,
    method: str,
    reference: str | None,
) -> ApplicantMoney:
    """Money at the office, with its receipt. The caller holds the lock of the application."""
    if method != "cash" and not reference:
        raise invalid("reference", "required")
    collecting.require_open_day(ctx, who.school_id, ctx.user.id)
    return _write(
        ctx, who, kind, fee_name, amount, method, reference,
        collected_by=ctx.user.full_name, collector_id=ctx.user.id, from_provider=False,
    )  # fmt: skip


def take_online(
    ctx: Context, who: Applicant, kind: str, fee_name: str, amount: int, reference: str
) -> ApplicantMoney:
    """Money that the provider confirmed. No person took it. The caller holds the lock."""
    return _write(
        ctx, who, kind, fee_name, amount, "online", reference,
        collected_by="Paid online", collector_id=None, from_provider=True,
    )  # fmt: skip


def _write(
    ctx: Context, who: Applicant, kind: str, fee_name: str, amount: int, method: str,
    reference: str | None, *, collected_by: str, collector_id: UUID | None, from_provider: bool,
) -> ApplicantMoney:  # fmt: skip
    position, number = collecting.next_number(ctx, who.school_id)
    content = {
        "school_name": ctx.grants.hierarchy.school_names[who.school_id],
        "full_name": who.full_name,
        "admission_number": who.number,
        "class_name": who.class_name,
        "section_name": None,
        "lines": [{"fee_head": fee_name, "instalment": None, "amount": amount}],
        "advance": 0,
        "amount": amount,
        "balance_after": 0,
        "collected_by": collected_by,
    }
    row = ApplicantMoney(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=who.school_id,
        campus_id=who.campus_id,
        application_id=who.application_id,
        kind=kind,
        amount=amount,
        method=method,
        reference=reference,
        on=academics.today(ctx),
        collector_id=collector_id,
        recorded_by=None if from_provider else collector_id,
        recorded_at=clock.now(),
        from_provider=from_provider,
        position=position,
        number=number,
        content=content,
    )
    ctx.db.add(row)
    ctx.db.flush()
    return row


def _refunded(
    ctx: Context, money_ids: Collection[UUID], states: tuple[str, ...]
) -> dict[UUID, int]:
    found: dict[UUID, int] = {}
    query = select(ApplicantRefund).where(
        ApplicantRefund.money_id.in_(money_ids), ApplicantRefund.status.in_(states)
    )
    for row in ctx.db.scalars(query):
        found[row.money_id] = found.get(row.money_id, 0) + row.amount
    return found


def money_of(ctx: Context, application_ids: Collection[UUID]) -> dict[UUID, list[dict[str, Any]]]:
    """What each application paid, and what of it was given back."""
    query = select(ApplicantMoney).where(ApplicantMoney.application_id.in_(application_ids))
    rows = list(ctx.db.scalars(query.order_by(ApplicantMoney.position)))
    back = _refunded(ctx, [r.id for r in rows], ("approved",))
    found: dict[UUID, list[dict[str, Any]]] = {i: [] for i in application_ids}
    for row in rows:
        found[row.application_id].append(
            {
                "id": row.id,
                "kind": row.kind,
                "amount": row.amount,
                "method": row.method,
                "on": row.on,
                "receipt_number": row.number,
                "refunded": back.get(row.id, 0),
            }
        )
    return found


def find(ctx: Context, money_id: UUID) -> ApplicantMoney:
    query = select(ApplicantMoney).where(ApplicantMoney.id == money_id)
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    return row


def numbers(ctx: Context, money_ids: Collection[UUID]) -> dict[UUID, str]:
    """The receipt number of each."""
    query = select(ApplicantMoney.id, ApplicantMoney.number).where(ApplicantMoney.id.in_(money_ids))
    return {id_: number for id_, number in ctx.db.execute(query)}


def receipt(row: ApplicantMoney) -> dict[str, Any]:
    content = {
        **row.content,
        "received_on": row.on.isoformat(),
        "method": row.method,
        "amount_in_words": in_words(row.amount),
    }
    return {"id": row.id, "number": row.number, "content": content}


def carry_over(ctx: Context, application_id: UUID, student_id: UUID, campus_id: UUID) -> None:
    """Put an admission fee into the new student's account, with its first receipt number."""
    query = select(ApplicantMoney).where(
        ApplicantMoney.application_id == application_id, ApplicantMoney.kind == "admission"
    )
    rows = list(ctx.db.scalars(query))
    waiting = select(ApplicantRefund.id).where(
        ApplicantRefund.money_id.in_([r.id for r in rows]), ApplicantRefund.status == "waiting"
    )
    if ctx.db.scalar(waiting.limit(1)):
        raise conflict("refund_waiting")
    for money in rows:
        _carry(ctx, money, student_id, campus_id)


def carry_one(ctx: Context, money: ApplicantMoney, student_id: UUID, campus_id: UUID) -> None:
    """An admission fee that arrives when the child is already a student."""
    _carry(ctx, money, student_id, campus_id)


def _carry(ctx: Context, money: ApplicantMoney, student_id: UUID, campus_id: UUID) -> None:
    left = money.amount - _refunded(ctx, [money.id], ("approved",)).get(money.id, 0)
    if not left:
        return
    account = ledger.load(ctx, money.school_id, {student_id: campus_id})[student_id]
    entry = ledger.add(
        ctx,
        account,
        "payment",
        -left,
        method=money.method,
        reference=money.reference,
        received_on=money.on,
        collector_id=money.collector_id,
        carried=True,
    )
    ledger.settle(ctx, account, entry, None)
    ctx.db.flush()
    ctx.db.add(
        Receipt(
            id=uuid7(),
            organization_id=ctx.organization.id,
            school_id=money.school_id,
            student_id=student_id,
            payment_id=entry.id,
            batch_id=money.id,
            position=money.position,
            number=money.number,
            content={**money.content, "amount": left},
            late_left_out=0,
            recorded_by=entry.recorded_by,
            from_provider=entry.from_provider,
            recorded_at=clock.now(),
        )
    )
    ledger.save(ctx, [account])
    if money.method == "online":
        online.note_carried(ctx, money.id, student_id, entry.id)


def ask_refund(
    ctx: Context, money: ApplicantMoney, amount: int, method: str, reason: str
) -> ApplicantRefund:
    """The first person. The caller holds the lock of the application."""
    if money.method == "online":
        method = "online"  # money goes back the way it came
    elif method == "online":
        raise invalid("method", "unknown")
    held = _refunded(ctx, [money.id], HELD).get(money.id, 0)
    if amount > money.amount - held:
        raise conflict("more_than_paid")
    row = ApplicantRefund(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=money.school_id,
        money_id=money.id,
        amount=amount,
        method=method,
        reason=reason,
        status="waiting",
        asked_by=ctx.user.id,
        version=1,
    )
    ctx.db.add(row)
    ctx.db.flush()
    return row


def refund_found(ctx: Context, refund_id: UUID) -> tuple[ApplicantRefund, ApplicantMoney]:
    query = select(ApplicantRefund).where(ApplicantRefund.id == refund_id).with_for_update()
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    return row, find(ctx, row.money_id)


def decide_refund(
    ctx: Context, row: ApplicantRefund, approve: bool, version: int, note: str | None
) -> ApplicantRefund:
    """The second person, who is never the one who asked."""
    if row.asked_by == ctx.user.id:
        raise conflict("own_request")
    if row.status != "waiting":
        raise conflict("already_decided")
    if row.version != version:
        raise conflict("changed")
    row.status = "approved" if approve else "refused"
    row.decided_by, row.note = ctx.user.id, note
    row.decided_on = academics.today(ctx)
    row.version += 1
    ctx.db.flush()
    if approve and row.method == "online":
        online.send_back_applicant(ctx, row.money_id, row.id, row.amount)
    return row


def provider_refused(ctx: Context, refund_id: UUID) -> None:
    """The money did not go back after all, so it is held again."""
    row, _ = refund_found(ctx, refund_id)
    row.status = "refused"
    row.note = "The payment provider refused the refund"
    row.version += 1
    ctx.db.flush()


def refunds(ctx: Context, school_id: UUID, status: str | None) -> list[ApplicantRefund]:
    query = select(ApplicantRefund).where(ApplicantRefund.school_id == school_id)
    if status:
        query = query.where(ApplicantRefund.status == status)
    return list(ctx.db.scalars(query.order_by(ApplicantRefund.id.desc()).limit(200)))


def described(ctx: Context, rows: Collection[ApplicantRefund]) -> list[dict[str, Any]]:
    people = identity.get_users(ctx.db, {r.asked_by for r in rows})
    fields = ("id", "money_id", "amount", "status", "reason", "version")
    return [
        {
            **{f: getattr(r, f) for f in fields},
            "asked_by": people[r.asked_by].full_name,
            "may_decide": r.status == "waiting" and r.asked_by != ctx.user.id,
        }
        for r in rows
    ]


# For the day of a collector and the collection reports.


def taken(ctx: Context, school_id: UUID, on: date, user_id: UUID) -> list[tuple[str, int]]:
    query = select(ApplicantMoney.method, ApplicantMoney.amount).where(
        ApplicantMoney.school_id == school_id,
        ApplicantMoney.collector_id == user_id,
        ApplicantMoney.on == on,
    )
    return [(method, amount) for method, amount in ctx.db.execute(query)]


def given_back(ctx: Context, school_id: UUID, on: date, user_id: UUID) -> list[tuple[str, int]]:
    query = select(ApplicantRefund.method, ApplicantRefund.amount).where(
        ApplicantRefund.school_id == school_id,
        ApplicantRefund.asked_by == user_id,
        ApplicantRefund.decided_on == on,
        ApplicantRefund.status == "approved",
        ApplicantRefund.method != "online",  # not out of anybody's drawer
    )
    return [(method, amount) for method, amount in ctx.db.execute(query)]


def in_period(
    ctx: Context, school_id: UUID, first: date, last: date, campuses: list[UUID]
) -> list[ApplicantMoney]:
    query = select(ApplicantMoney).where(
        ApplicantMoney.school_id == school_id,
        ApplicantMoney.on.between(first, last),
        ApplicantMoney.campus_id.in_(campuses),
    )
    return list(ctx.db.scalars(query))


def returned(ctx: Context, school_id: UUID, first: date, last: date, campuses: list[UUID]) -> int:
    rows = ctx.db.execute(
        select(ApplicantRefund.amount)
        .join(ApplicantMoney, ApplicantMoney.id == ApplicantRefund.money_id)
        .where(
            ApplicantRefund.school_id == school_id,
            ApplicantRefund.status == "approved",
            ApplicantRefund.decided_on.between(first, last),
            ApplicantMoney.campus_id.in_(campuses),
        )
    )
    return sum(amount for (amount,) in rows)
