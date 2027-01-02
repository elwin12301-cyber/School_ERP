"""Late, lost and damaged amounts. The only file of the library that touches money."""

from collections.abc import Iterable
from datetime import date, timedelta
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import select

from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.access import public as access
from erp.modules.attendance import public as attendance
from erp.modules.fees import public as fees
from erp.modules.library import borrowers, reach
from erp.modules.library import schemas as s
from erp.modules.library.models import Charge, Copy, Loan, Settings, Title

SUNDAY = 6


def days_late(
    ctx: Context, settings: Settings, school_id: UUID, campus_id: UUID, due: date, back: date
) -> int:
    """Days after the due date, without Sundays and holidays if the school leaves them out."""
    if back <= due:
        return 0
    first = due + timedelta(days=1)
    days = [first + timedelta(days=i) for i in range((back - due).days)]
    if not settings.skip_holidays:
        return len(days)
    holidays, working = attendance.staff_calendar(ctx, school_id, campus_id, first, back)
    return sum(d not in holidays and (d.weekday() != SUNDAY or d in working) for d in days)


def late(ctx: Context, loan: Loan, back: date) -> Charge | None:
    settings = reach.settings(ctx, loan.school_id)
    rule = settings.students if loan.student_id else settings.staff
    days = days_late(ctx, settings, loan.school_id, loan.campus_id, loan.due_on, back)
    amount = days * int(rule["fine_per_day"] or 0)
    if rule["highest_fine"] is not None:
        amount = min(amount, int(rule["highest_fine"]))
    return make(ctx, loan, "late", amount, back) if amount else None


def _to_fees(ctx: Context, row: Charge, student_id: UUID) -> bool:
    """Charge a student's fine, if the school named a fee head for the library."""
    settings = reach.settings(ctx, row.school_id)
    if settings.fee_head_id is None:
        return False
    row.fee_entry_id = fees.library.fine(
        ctx, row.school_id, row.campus_id, student_id, settings.fee_head_id, row.amount, row.on
    )
    row.state = "charged"
    return True


def make(ctx: Context, loan: Loan, kind: str, amount: int, on: date) -> Charge:
    """A staff fine stays open here; a student's goes to the fee account."""
    row = Charge(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=loan.school_id,
        campus_id=loan.campus_id,
        loan_id=loan.id,
        kind=kind,
        amount=amount,
        on=on,
        state="open",
        version=1,
    )
    # Without a current year the return is still taken; the charge stays open to be made later.
    has_year = any(y.status == "current" for y in academics.years_of(ctx, loan.school_id))
    if loan.student_id and has_year:
        _to_fees(ctx, row, loan.student_id)
    ctx.db.add(row)
    ctx.db.flush()
    reach.record(ctx, "library_fine.made", loan.school_id, loan.campus_id, kind=kind, amount=amount)
    return row


def shown(ctx: Context, school_id: UUID, rows: Iterable[Charge]) -> list[dict[str, Any]]:
    """With the state that the fee account gives to a student's charge."""
    rows = list(rows)
    query = (
        select(Loan.id, Loan.student_id, Loan.staff_id, Title.name)
        .join(Copy, Copy.id == Loan.copy_id)
        .join(Title, Title.id == Copy.title_id)
        .where(Loan.id.in_([r.loan_id for r in rows]))
    )
    loans = {row.id: row for row in ctx.db.execute(query)}
    people = borrowers.load(ctx, school_id, [borrowers.key_of(x) for x in loans.values()])
    entries = {r.fee_entry_id for r in rows if r.fee_entry_id}
    places = {loans[r.loan_id].student_id: r.campus_id for r in rows if loans[r.loan_id].student_id}
    states = fees.library.standing(ctx, school_id, places, entries)
    return [
        {
            "id": r.id,
            "loan_id": r.loan_id,
            "title": loans[r.loan_id].name,
            "borrower": people[borrowers.key_of(loans[r.loan_id])].shown(),
            "kind": r.kind,
            "amount": r.amount,
            "state": states.get(r.fee_entry_id, r.state) if r.fee_entry_id else r.state,
            "on": r.on,
            "version": r.version,
        }
        for r in rows
    ]


def listed(ctx: Context, campus_id: UUID) -> dict[str, Any]:
    """For the desk, and for whoever approves a waiver."""
    school_id = ctx.grants.hierarchy.campus_schools.get(campus_id)
    scope = access.campus(school_id, campus_id) if school_id else None
    code = reach.LEND if scope and ctx.grants.allows(reach.LEND, scope) else reach.APPROVE
    school_id = reach.campus(ctx, campus_id, code)
    query = select(Charge).where(Charge.campus_id == campus_id)
    rows = ctx.db.scalars(query.order_by(Charge.id.desc()).limit(300))
    return {"items": shown(ctx, school_id, rows)}


def _find(ctx: Context, charge_id: UUID, code: str, version: int) -> tuple[Charge, Loan]:
    query = select(Charge).where(Charge.id == charge_id).with_for_update()
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    reach.campus(ctx, row.campus_id, code, change=True)
    if row.version != version:
        raise conflict("changed")
    loan = ctx.db.get(Loan, row.loan_id)
    if loan is None:
        raise not_found()
    return row, loan


def act(ctx: Context, charge_id: UUID, body: s.LibraryChargeAction) -> dict[str, Any]:
    row, loan = _find(ctx, charge_id, reach.LEND, body.version)
    if body.action == "charge":
        if row.state != "open" or loan.student_id is None:
            raise conflict("status_conflict")
        if not _to_fees(ctx, row, loan.student_id):
            raise conflict("no_fee_head")
    elif body.action == "paid":
        if row.state != "open" or loan.staff_id is None:
            raise conflict("status_conflict")
        row.state = "paid"
    else:
        if not body.reason:
            raise invalid("reason", "required")
        if row.fee_entry_id and loan.student_id:
            # The second person decides in the fees screens (feature 005).
            fees.library.ask_reversal(
                ctx, row.school_id, row.campus_id, loan.student_id, row.fee_entry_id, body.reason
            )
        elif row.state == "open":
            row.state, row.asked_by = "waiting", ctx.user.id
        else:
            raise conflict("status_conflict")
    row.version += 1
    ctx.db.flush()
    reach.record(
        ctx, "library_fine.changed", row.school_id, row.campus_id, change=body.action,
        amount=row.amount, reason=body.reason,
    )  # fmt: skip
    return shown(ctx, row.school_id, [row])[0]


def decide(ctx: Context, charge_id: UUID, body: s.LibraryDecision) -> dict[str, Any]:
    """Waiving a staff fine needs someone other than the one who asked."""
    row, _ = _find(ctx, charge_id, reach.APPROVE, body.version)
    if row.state != "waiting" or row.fee_entry_id:
        raise conflict("status_conflict")
    if row.asked_by == ctx.user.id:
        raise conflict("own_request")
    row.state = "waived" if body.approve else "open"
    row.decided_by = ctx.user.id
    row.version += 1
    ctx.db.flush()
    reach.record(
        ctx, "library_fine.changed", row.school_id, row.campus_id,
        change="approved" if body.approve else "refused", amount=row.amount,
    )  # fmt: skip
    return shown(ctx, row.school_id, [row])[0]
