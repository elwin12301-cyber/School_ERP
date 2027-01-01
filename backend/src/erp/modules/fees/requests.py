"""Concessions, reversals and refunds: asked for by one person, approved by another (R7)."""

from datetime import date
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import select

from erp.core import clock, idempotency, paging
from erp.core.errors import AppError, conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.access import public as access
from erp.modules.fees import accounts, collecting, ledger, online
from erp.modules.fees import schemas as s
from erp.modules.fees.ledger import Account, Due
from erp.modules.fees.models import ConcessionGrant, ConcessionKind, FeeEntry, FeeRequest
from erp.modules.fees.rules import hundredths, part
from erp.modules.identity import public as identity
from erp.modules.students import public as students


def _dues(account: Account, row: FeeRequest) -> list[Due]:
    known = {d.entry.id: d for d in account.dues if d.entry.kind in ledger.DUES}
    wanted = [UUID(i) for i in row.details.get("charge_ids", [])]
    if any(i not in known for i in wanted):
        raise conflict("already_decided")  # a charge was reversed meanwhile
    return [known[i] for i in wanted]


def _less(row: FeeRequest, due: Due) -> int:
    percent = row.details.get("percent")
    return part(due.entry.amount, percent) if percent is not None else row.amount or 0


def effect(account: Account, row: FeeRequest) -> int:
    """What the request is worth now. Refuses what is impossible."""
    if row.kind == "refund":
        amount = row.amount or 0
        if row.method != "online":
            ledger.at_the_office(account, amount)
        elif amount > ledger.returnable(account, _online_payment(account, row)):
            raise conflict("more_than_advance")
        return amount
    if row.kind == "reversal":
        entry = account.entry(row.entry_id) if row.entry_id else None
        if entry is None or entry.id in account.reversed_ids:
            raise conflict("already_decided")
        if entry.method == "online":
            raise conflict("use_refund")
        return abs(entry.amount)
    total = 0
    for due in _dues(account, row):
        less = _less(row, due)
        if less > due.entry.amount - due.concession:
            raise conflict("more_than_owed")
        total += less
    return total


def _online_payment(account: Account, row: FeeRequest) -> FeeEntry:
    entry = account.entry(row.entry_id) if row.entry_id else None
    if entry is None or entry.kind != "payment" or entry.method != "online":
        raise invalid("entry_id", "unknown")
    return entry


def _summary(ctx: Context, account: Account, row: FeeRequest) -> str:
    """In words, for the person who decides."""
    names = accounts.Names(ctx, [account])
    if row.kind == "refund" and row.method == "online":
        entry = account.entry(row.entry_id) if row.entry_id else None
        return (
            f"Refund of the online payment of {entry.on.day} {entry.on:%b %Y}"
            if entry
            else "Refund"
        )
    if row.kind == "refund":
        return f"Refund by {(row.method or '').replace('_', ' ')}"
    if row.kind == "reversal":
        entry = account.entry(row.entry_id) if row.entry_id else None
        if entry is None:
            return "Reversal"
        if entry.kind == "payment":
            return f"Cancel the receipt of {entry.on}"
        return f"Reverse the {entry.kind.replace('_', ' ')} {names.head(entry)}".strip()
    kind = ctx.db.scalar(
        select(ConcessionKind.name).where(ConcessionKind.id == row.concession_kind_id)
    )
    heads = sorted(
        {
            names.head(e)
            for i in row.details.get("charge_ids", [])
            if (e := account.entry(UUID(i))) is not None
        }
    )
    percent = row.details.get("percent")
    size = f"{percent / 100:g}% " if percent is not None else ""
    later = ", also later charges" if row.details.get("later_charges") else ""
    return f"{kind}: {size}off {', '.join(heads)}{later}"


def _described(ctx: Context, rows: list[FeeRequest]) -> list[dict[str, Any]]:
    seen = students.many(ctx, {r.student_id for r in rows})
    rows = [
        r
        for r in rows
        if r.student_id in seen and seen[r.student_id].admission.school_id == r.school_id
    ]
    shown = [seen[i] for i in {r.student_id for r in rows}]
    all_accounts, places = accounts.load(ctx, shown), students.place_of(ctx, shown)
    people = identity.get_users(
        ctx.db, {r.asked_by for r in rows} | {r.decided_by for r in rows if r.decided_by}
    )
    result = []
    for r in rows:
        account = all_accounts[r.student_id]
        try:
            worth = effect(account, r) if r.status == "waiting" else r.details.get("worth", 0)
        except AppError:
            worth = r.details.get("worth", 0)
        place = places.get(r.student_id)
        may = r.asked_by != ctx.user.id and ctx.grants.allows(
            "fee.approve", access.campus(r.school_id, r.campus_id)
        )
        result.append(
            {
                "id": r.id,
                "student_id": r.student_id,
                "full_name": seen[r.student_id].name,
                "class_name": place.label if place else None,
                "kind": r.kind,
                "status": r.status,
                "amount": worth,
                "summary": _summary(ctx, account, r),
                "reason": r.reason,
                "asked_by": people[r.asked_by].full_name,
                "asked_at": r.created_at,
                "decided_by": people[r.decided_by].full_name if r.decided_by else None,
                "decided_at": r.decided_at,
                "decision_note": r.note,
                "may_decide": may and r.status == "waiting",
                "version": r.version,
            }
        )
    return result


def ask(ctx: Context, student_id: UUID, key: str, body: s.RequestCreate) -> Any:
    seen, account = accounts.change(ctx, student_id, "fee.request")
    asked = {"student": str(student_id), **body.model_dump(mode="json")}
    if earlier := idempotency.previous(ctx.db, "askFeeRequest", key, asked):
        return _described(ctx, [ctx.db.get_one(FeeRequest, earlier)])[0]
    row = FeeRequest(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=account.school_id,
        campus_id=account.campus_id,
        student_id=student_id,
        kind=body.kind,
        status="waiting",
        details={},
        reason=body.reason,
        asked_by=ctx.user.id,
        version=1,
    )
    if body.kind == "concession":
        _concession(ctx, account, row, body)
    elif body.kind == "refund":
        if body.amount is None or body.method is None:
            raise invalid("amount" if body.amount is None else "method", "required")
        if body.method == "online":
            row.entry_id = body.entry_id
        elif body.method != "cash" and not body.reference:
            raise invalid("reference", "required")
        row.amount, row.method, row.reference = body.amount, body.method, body.reference
    else:
        entry = account.entry(body.entry_id) if body.entry_id else None
        if entry is None or entry.kind in ("reversal", "refund"):
            raise invalid("entry_id", "unknown")
        row.entry_id = entry.id
        waiting = select(FeeRequest.id).where(
            FeeRequest.entry_id == entry.id, FeeRequest.status == "waiting"
        )
        if ctx.db.scalar(waiting):
            raise conflict("already_decided")
    worth = effect(account, row)
    row.details = {**row.details, "worth": worth}
    ctx.db.add(row)
    ctx.db.flush()
    ctx.db.refresh(row)
    idempotency.remember(ctx.db, "askFeeRequest", key, asked, row.id)
    new = {"kind": row.kind, "amount": worth, "reason": row.reason}
    students.record(ctx, seen, "fee.requested", new=new)
    return _described(ctx, [row])[0]


def _concession(ctx: Context, account: Account, row: FeeRequest, body: s.RequestCreate) -> None:
    if (body.percent is None) == (body.amount is None):
        raise invalid("percent", "required")
    if not body.charge_ids:
        raise invalid("charge_ids", "required")
    kind = select(ConcessionKind.id).where(
        ConcessionKind.id == body.concession_kind_id,
        ConcessionKind.school_id == account.school_id,
        ConcessionKind.status == "active",
    )
    if body.concession_kind_id is None or ctx.db.scalar(kind) is None:
        raise invalid("concession_kind_id", "unknown")
    known = {d.entry.id for d in account.dues}
    if not set(body.charge_ids) <= known:
        raise invalid("charge_ids", "unknown")
    row.concession_kind_id = body.concession_kind_id
    row.amount = body.amount
    row.details = {
        "charge_ids": [str(i) for i in body.charge_ids],
        "percent": hundredths(body.percent) if body.percent is not None else None,
        "later_charges": body.later_charges,
        "until": str(body.until) if body.until else None,
    }


def listing(
    ctx: Context, school_id: UUID, status: str | None, student_id: UUID | None, cursor: str | None
) -> Any:
    accounts.require_school(ctx, school_id)
    query = select(FeeRequest).where(
        FeeRequest.school_id == school_id,
        FeeRequest.campus_id.in_(accounts.campuses(ctx, school_id)),
    )
    if status:
        query = query.where(FeeRequest.status == status)
    if student_id:
        query = query.where(FeeRequest.student_id == student_id)
    rows, following = paging.page(ctx.db, query, FeeRequest.id, cursor, 50)
    return {"items": _described(ctx, rows), "next_cursor": following}


def _find(ctx: Context, id_: UUID, code: str) -> tuple[students.Seen, Account, FeeRequest]:
    query = select(FeeRequest).where(FeeRequest.id == id_)
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    if accounts.see(ctx, row.student_id).admission.school_id != row.school_id:
        raise not_found()
    seen, account = accounts.change(ctx, row.student_id, code)
    row = ctx.db.scalars(query).one()
    if row.status != "waiting":
        raise conflict("already_decided")
    return seen, account, row


def decide(ctx: Context, fee_request_id: UUID, body: s.Decision) -> Any:
    """Nothing in the account changes until a second person agrees (FR-015)."""
    seen, account, row = _find(ctx, fee_request_id, "fee.approve")
    if row.asked_by == ctx.user.id:
        raise AppError(403, "own_request")
    if row.version != body.version:
        raise conflict("changed")
    if not body.approve and not body.note:
        raise AppError(422, "reason_required", fields={"note": "required"})
    row.version += 1
    row.status = "approved" if body.approve else "refused"
    row.decided_by, row.decided_at, row.note = ctx.user.id, clock.now(), body.note
    ctx.db.flush()
    if body.approve:
        row.details = {**row.details, "worth": effect(account, row)}
        _carry_out(ctx, account, row)
        ledger.save(ctx, [account])
    new = {
        "kind": row.kind,
        "amount": row.details.get("worth"),
        "note": body.note,
        "balance": account.balance,
    }
    students.record(ctx, seen, f"fee.{row.status}", new=new)
    return _described(ctx, [row])[0]


def _carry_out(ctx: Context, account: Account, row: FeeRequest) -> None:
    values: dict[str, Any] = {"request_id": row.id, "reason": row.reason}
    if row.kind == "refund" and row.method == "online":
        payment = _online_payment(account, row)
        refund = ledger.refund_online(ctx, account, payment, row.amount or 0, **values)
        online.send_back(ctx, row.id, payment, refund)
        return
    if row.kind == "refund":
        # The money leaves the box of the person who asked, and so belongs to their day.
        collecting.require_open_day(ctx, row.school_id, row.asked_by)
        ledger.refund(
            ctx,
            account,
            row.amount or 0,
            method=row.method,
            reference=row.reference,
            collector_id=row.asked_by,
            **values,
        )
        return
    if row.kind == "reversal":
        entry = account.entry(row.entry_id) if row.entry_id else None
        assert entry is not None  # noqa: S101  checked by effect
        ledger.reverse(ctx, account, entry, **values)
        return
    heads = set()
    for due in _dues(account, row):
        ledger.concede(ctx, account, due, _less(row, due), **values)
        if due.entry.fee_head_id and due.entry.year_id and due.entry.kind == "charge":
            heads.add((due.entry.year_id, due.entry.fee_head_id))
    if row.details.get("later_charges"):
        until = row.details.get("until")
        for year_id, head in sorted(heads):
            ctx.db.add(
                ConcessionGrant(
                    id=uuid7(),
                    organization_id=ctx.organization.id,
                    school_id=row.school_id,
                    student_id=row.student_id,
                    year_id=year_id,
                    fee_head_id=head,
                    request_id=row.id,
                    percent=row.details.get("percent"),
                    amount=row.amount,
                    until=date.fromisoformat(until) if until else None,
                )
            )


def withdraw(ctx: Context, fee_request_id: UUID) -> Any:
    seen, _, row = _find(ctx, fee_request_id, "fee.request")
    if row.asked_by != ctx.user.id:
        raise not_found()
    row.status = "withdrawn"
    row.version += 1
    ctx.db.flush()
    students.record(ctx, seen, "fee.withdrawn", new={"kind": row.kind})
    return _described(ctx, [row])[0]
