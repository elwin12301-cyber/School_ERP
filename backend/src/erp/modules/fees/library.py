"""What the library may do with fees (feature 012, research R2).

The school names one optional fee head. A fine is one charge with no instalment and no
concession. It is never removed here: a reversal is asked for and a second person decides.
"""

from collections.abc import Collection
from datetime import date
from uuid import UUID

from sqlalchemy import select

from erp.core.errors import conflict
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.fees import ledger, managed, transport
from erp.modules.fees.models import FeeRequest
from erp.modules.students import public as students

MANAGED = "library"


def use_head(ctx: Context, school_id: UUID, head_id: UUID | None) -> None:
    managed.use_head(ctx, school_id, head_id, MANAGED)


def fine(
    ctx: Context,
    school_id: UUID,
    campus_id: UUID,
    student_id: UUID,
    head_id: UUID,
    amount: int,
    due_on: date,
) -> UUID:
    """Charge a fine in the current year. Returns the fee entry."""
    year = next((y for y in academics.years_of(ctx, school_id) if y.status == "current"), None)
    if year is None:
        raise conflict("no_current_year")
    academics.lock(ctx, school_id)
    students.lock(ctx, [student_id])
    account = ledger.load(ctx, school_id, {student_id: campus_id})[student_id]
    entry = ledger.charge(ctx, account, amount, due_on, fee_head_id=head_id, year_id=year.id)
    ledger.save(ctx, [account])
    return entry.id


def standing(
    ctx: Context, school_id: UUID, campuses: dict[UUID, UUID], entry_ids: Collection[UUID]
) -> dict[UUID, str]:
    """For each fine: charged, paid, waiting (for a reversal) or waived. Keys are entries."""
    if not entry_ids:
        return {}
    accounts = ledger.load(ctx, school_id, campuses)
    query = select(FeeRequest.entry_id).where(
        FeeRequest.student_id.in_(campuses), FeeRequest.status == "waiting"
    )
    waiting = set(ctx.db.scalars(query))
    found: dict[UUID, str] = {}
    for account in accounts.values():
        dues = {d.entry.id: d for d in account.dues}
        for entry in account.entries:
            id_ = entry.id
            if id_ not in entry_ids:
                continue
            due = dues.get(id_)
            if id_ in account.reversed_ids:
                found[id_] = "waived"
            elif id_ in waiting:
                found[id_] = "waiting"
            elif due and due.left == 0 and due.paid > 0:
                found[id_] = "paid"
            else:
                found[id_] = "charged"
    return found


def ask_reversal(
    ctx: Context, school_id: UUID, campus_id: UUID, student_id: UUID, entry_id: UUID, reason: str
) -> None:
    """A paid fine is refunded with the fees screens, not here."""
    if not transport.ask_reversal(ctx, school_id, campus_id, student_id, [entry_id], reason):
        raise conflict("fine_paid")
