"""Accounts of students, as shown to people who may see fees (Story 4)."""

from collections.abc import Collection
from typing import Any
from uuid import UUID

from sqlalchemy import func, select

from erp.core.errors import not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.access import public as access
from erp.modules.fees import ledger
from erp.modules.fees.ledger import Account
from erp.modules.fees.models import (
    ChequeResult,
    FeeHead,
    FeeInstalment,
    FeeRequest,
    FeeSettings,
    OptionalFee,
    Receipt,
)
from erp.modules.fees.rules import LateRule
from erp.modules.identity import public as identity
from erp.modules.students import public as students
from erp.modules.students.public import Seen

PROVIDER = "Payment provider"  # recorded online payments, which no person enters


def see(ctx: Context, student_id: UUID) -> Seen:
    """A student whose fees the person may see. The account is that of the school they reach."""
    seen = students.see(ctx, student_id)
    if not ctx.grants.allows("fee.view", seen.scope):
        raise not_found()
    return seen


def change(ctx: Context, student_id: UUID, code: str) -> tuple[Seen, Account]:
    """Before anything is recorded. Holds the lock of the student until the end."""
    see(ctx, student_id)
    seen = students.change(ctx, student_id, code, own_history=True)
    return seen, load(ctx, [seen])[student_id]


def load(ctx: Context, found: Collection[Seen]) -> dict[UUID, Account]:
    schools = {s.admission.school_id for s in found}
    result: dict[UUID, Account] = {}
    for school_id in schools:
        places = {
            s.student.id: s.admission.campus_id for s in found if s.admission.school_id == school_id
        }
        result |= ledger.load(ctx, school_id, places)
    return result


def settings(ctx: Context, school_id: UUID) -> FeeSettings:
    """The school's settings. Until the first change they are the usual ones, with version 0."""
    query = select(FeeSettings).where(FeeSettings.school_id == school_id)
    return ctx.db.scalars(query).one_or_none() or FeeSettings(
        school_id=school_id,
        organization_id=ctx.organization.id,
        receipt_prefix="",
        next_receipt=1,
        cheque_return_charge=None,
        late_grace=None,
        late_per=None,
        late_amount=None,
        late_maximum=None,
        version=0,
    )


def late_rule(row: FeeSettings) -> LateRule | None:
    if row.late_amount is None or row.late_grace is None or row.late_per is None:
        return None
    return LateRule(row.late_grace, row.late_per, row.late_amount, row.late_maximum)


def late_fees(ctx: Context, account: Account) -> dict[UUID, int]:
    """Suggested late fees by charge. Never for a charge that already has one (research R9)."""
    rule = late_rule(settings(ctx, account.school_id))
    if rule is None:
        return {}
    now, dues = academics.today(ctx), account.dues
    has = {d.entry.charge_id for d in dues if d.entry.kind == "late_fee"}
    return {
        d.entry.id: fee
        for d in dues
        if d.entry.kind == "charge" and d.left > 0 and d.entry.id not in has and d.entry.due_on
        if (fee := rule.fee(d.entry.due_on, now)) > 0
    }


class Names:
    """Names of everything that entries refer to."""

    def __init__(self, ctx: Context, account_list: Collection[Account]) -> None:
        entries = [e for a in account_list for e in a.entries]
        heads = {e.fee_head_id for e in entries if e.fee_head_id}
        parts = {e.instalment_id for e in entries if e.instalment_id}
        self.heads = _named(ctx, FeeHead, heads)
        self.instalments = _named(ctx, FeeInstalment, parts)
        self.years: dict[Any, str] = {
            y: academics.find_year(ctx, y).name for y in {e.year_id for e in entries if e.year_id}
        }

    def head(self, entry: Any) -> str:
        if entry.kind == "late_fee":
            return "Late fee"
        return self.heads.get(entry.fee_head_id) or "Returned cheque"


def _named(ctx: Context, table: Any, ids: Collection[UUID]) -> dict[Any, str]:
    return {i: n for i, n in ctx.db.execute(select(table.id, table.name).where(table.id.in_(ids)))}


def describe(ctx: Context, seen: Seen, account: Account) -> dict[str, Any]:
    names, now = Names(ctx, [account]), academics.today(ctx)
    late = late_fees(ctx, account)
    dues: list[dict[str, Any]] = [
        {
            "charge_id": d.entry.id,
            "fee_head": names.head(d.entry),
            "instalment": names.instalments.get(d.entry.instalment_id),
            "year_name": names.years.get(d.entry.year_id) or "",
            "due_on": d.entry.due_on or d.entry.on,
            "amount": d.entry.amount,
            "concession": d.concession,
            "paid": d.paid,
            "left": d.left,
            "overdue": d.left > 0 and (d.entry.due_on or d.entry.on) < now,
            "late_fee": late.get(d.entry.id, 0),
        }
        for d in account.dues
    ]
    place = students.place_of(ctx, [seen]).get(seen.student.id)
    waiting = select(func.count()).where(
        FeeRequest.student_id == seen.student.id,
        FeeRequest.school_id == account.school_id,
        FeeRequest.status == "waiting",
    )
    may = {"charge": "fee.charge", "collect": "fee.collect", "ask": "fee.request"}
    return {
        "student_id": seen.student.id,
        "school_id": account.school_id,
        "year_id": place.year.id if place and place.school_id == account.school_id else None,
        "full_name": seen.name,
        "class_name": place.class_name if place else None,
        "section_name": place.name if place else None,
        "admission_number": seen.admission.number,
        "balance": account.balance,
        "overdue": sum(d["left"] for d in dues if d["overdue"]),
        "advance": account.advance,
        "dues": [d for d in dues if d["left"] > 0],
        "entries": _entries(ctx, account, names),
        "optional_fees": _optional(ctx, seen, account.school_id, place),
        "waiting_requests": ctx.db.scalar(waiting) or 0,
        "can": [name for name, code in may.items() if ctx.grants.allows(code, seen.scope)],
    }


def _entries(ctx: Context, account: Account, names: Names) -> list[dict[str, Any]]:
    ids = [e.id for e in account.entries]
    receipts = {
        r.payment_id: r for r in ctx.db.scalars(select(Receipt).where(Receipt.payment_id.in_(ids)))
    }
    cheques = {
        i: result
        for i, result in ctx.db.execute(
            select(ChequeResult.payment_id, ChequeResult.result).where(
                ChequeResult.payment_id.in_(ids)
            )
        )
    }
    people = identity.get_users(ctx.db, {e.recorded_by for e in account.entries if e.recorded_by})
    gone, balance, result = account.reversed_ids, 0, []
    for e in account.entries:
        balance += e.amount
        about = account.entry(e.reverses_id or e.charge_id or e.id) or e
        receipt = receipts.get(about.id)
        named = about.kind in ledger.DUES
        result.append(
            {
                "id": e.id,
                "kind": e.kind,
                "on": e.on,
                "amount": e.amount,
                "balance": balance,
                "fee_head": names.head(about) if named else None,
                "instalment": names.instalments.get(about.instalment_id) if named else None,
                "due_on": e.due_on,
                "method": e.method,
                "reference": e.reference,
                "receipt_id": receipt.id if receipt else None,
                "receipt_number": receipt.number if receipt else None,
                "reversed": e.id in gone,
                "cleared": cheques.get(e.id) == "cleared" if e.method == "cheque" else None,
                "reason": e.reason,
                "by": people[e.recorded_by].full_name if e.recorded_by else PROVIDER,
                "at": e.recorded_at,
            }
        )
    return result[::-1]


def _optional(
    ctx: Context, seen: Seen, school_id: UUID, place: academics.SectionInfo | None
) -> list[dict[str, Any]]:
    """Optional fees of the student's year."""
    if place is None or place.school_id != school_id:
        return []
    heads = ctx.db.scalars(
        select(FeeHead)
        .where(
            FeeHead.school_id == school_id,
            FeeHead.applies_to == "optional",
            FeeHead.status == "active",
        )
        .order_by(FeeHead.name)
    ).all()
    chosen = set(
        ctx.db.scalars(
            select(OptionalFee.fee_head_id).where(
                OptionalFee.student_id == seen.student.id, OptionalFee.year_id == place.year.id
            )
        )
    )
    return [{"fee_head_id": h.id, "name": h.name, "chosen": h.id in chosen} for h in heads]


def view(ctx: Context, student_id: UUID) -> Any:
    seen = see(ctx, student_id)
    return describe(ctx, seen, load(ctx, [seen])[student_id])


def require_school(ctx: Context, school_id: UUID, code: str = "fee.view") -> None:
    known = school_id in ctx.grants.hierarchy.school_names
    if not known or not ctx.grants.holds_in_school(code, school_id):
        raise not_found()


def campus_school(ctx: Context, campus_id: UUID, code: str) -> UUID:
    school_id = ctx.grants.hierarchy.campus_schools.get(campus_id)
    if school_id is None:
        raise not_found()
    scope = access.campus(school_id, campus_id)
    if not ctx.grants.allows(code, scope):
        if ctx.grants.allows("fee.view", scope):
            raise access.denied(code, scope)
        raise not_found()
    return school_id


def campuses(ctx: Context, school_id: UUID, code: str = "fee.view") -> list[UUID]:
    """Campuses of a school where the person holds a permission."""
    return [
        c
        for c, s in ctx.grants.hierarchy.campus_schools.items()
        if s == school_id and ctx.grants.allows(code, access.campus(s, c))
    ]
