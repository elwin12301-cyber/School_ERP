"""What transport may do with fees (feature 011, research R2 and R3).

The school names one optional fee head. Transport charges it for each instalment of the year; the
class plan leaves it alone. A charge is never removed here: a reversal is asked for, and a second
person decides, as for any other (FR-015 of feature 005).
"""

from collections.abc import Collection
from dataclasses import dataclass
from datetime import date
from uuid import UUID, uuid7

from sqlalchemy import select

from erp.core.errors import invalid
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.fees import charging, ledger, requests
from erp.modules.fees.models import FeeAmount, FeeEntry, FeeHead, FeeInstalment, FeeRequest
from erp.modules.students import public as students

MANAGED = "transport"


@dataclass(frozen=True)
class Instalment:
    id: UUID
    name: str
    due_on: date


@dataclass(frozen=True)
class Charged:
    entry_id: UUID
    amount: int
    paid: bool  # wholly or in part
    waiting: bool  # a reversal is waiting for approval


def use_head(ctx: Context, school_id: UUID, head_id: UUID | None) -> None:
    """From now on this head is charged by transport, and the one before it is not."""
    heads = list(ctx.db.scalars(select(FeeHead).where(FeeHead.school_id == school_id)))
    chosen = next((h for h in heads if h.id == head_id), None)
    if head_id is not None:
        if chosen is None or chosen.status != "active" or chosen.applies_to != "optional":
            raise invalid("fee_head_id", "unknown")
        in_plan = select(FeeAmount.fee_head_id).where(FeeAmount.fee_head_id == head_id).limit(1)
        if ctx.db.scalar(in_plan):
            raise invalid("fee_head_id", "in_use")
    for head in heads:
        head.managed_by = MANAGED if head is chosen else None
    ctx.db.flush()


def instalments(ctx: Context, year_id: UUID) -> list[Instalment]:
    row = FeeInstalment
    query = select(row.id, row.name, row.due_on).where(row.year_id == year_id).order_by(row.due_on)
    return [Instalment(*found) for found in ctx.db.execute(query)]


def charged(
    ctx: Context, school_id: UUID, head_id: UUID, year_id: UUID, places: dict[UUID, UUID]
) -> dict[tuple[UUID, UUID], Charged]:
    """Charges of the head that stand. Keys are student and instalment; places give campuses."""
    if not places:
        return {}
    accounts = ledger.load(ctx, school_id, places)
    query = select(FeeRequest.entry_id).where(
        FeeRequest.student_id.in_(places), FeeRequest.status == "waiting"
    )
    waiting = set(ctx.db.scalars(query))
    found: dict[tuple[UUID, UUID], Charged] = {}
    for student_id, account in accounts.items():
        for due in account.dues:
            entry = due.entry
            if entry.kind != "charge" or entry.instalment_id is None:
                continue
            if (entry.fee_head_id, entry.year_id) != (head_id, year_id):
                continue
            if entry.id in account.reversed_ids:
                continue
            found[(student_id, entry.instalment_id)] = Charged(
                entry.id, entry.amount, due.paid > 0, entry.id in waiting
            )
    return found


def charge(
    ctx: Context,
    school_id: UUID,
    campus_id: UUID,
    student_id: UUID,
    head_id: UUID,
    year_id: UUID,
    class_id: UUID | None,
    wanted: dict[UUID, int],
) -> int:
    """Charge the instalments that have no charge yet. Returns how many were made."""
    due = {i.id: i.due_on for i in instalments(ctx, year_id)}
    academics.lock(ctx, school_id)
    students.lock(ctx, [student_id])
    account = ledger.load(ctx, school_id, {student_id: campus_id})[student_id]
    grants = charging._grants(ctx, [student_id])[student_id]
    standing = charging._open_charges(account)
    made = 0
    for instalment_id, amount in sorted(wanted.items(), key=lambda pair: due[pair[0]]):
        existing = standing.get((head_id, instalment_id))
        if amount <= 0 or (existing and existing.entry.id not in account.reversed_ids):
            continue
        charging.add_charge(
            ctx, account, amount, due[instalment_id], grants,
            fee_head_id=head_id, instalment_id=instalment_id, year_id=year_id, class_id=class_id,
        )  # fmt: skip
        made += 1
    ledger.save(ctx, [account])
    return made


def ask_reversal(
    ctx: Context,
    school_id: UUID,
    campus_id: UUID,
    student_id: UUID,
    entry_ids: Collection[UUID],
    reason: str,
) -> int:
    """Ask a second person to take back charges that nobody has paid yet."""
    if not entry_ids:
        return 0
    academics.lock(ctx, school_id)
    students.lock(ctx, [student_id])
    account = ledger.load(ctx, school_id, {student_id: campus_id})[student_id]
    waiting = set(
        ctx.db.scalars(
            select(FeeRequest.entry_id).where(
                FeeRequest.student_id == student_id, FeeRequest.status == "waiting"
            )
        )
    )
    asked = 0
    for due in account.dues:
        entry: FeeEntry = due.entry
        if entry.id not in entry_ids or entry.id in waiting or due.paid > 0:
            continue
        row = FeeRequest(
            id=uuid7(),
            organization_id=ctx.organization.id,
            school_id=school_id,
            campus_id=campus_id,
            student_id=student_id,
            kind="reversal",
            status="waiting",
            entry_id=entry.id,
            details={},
            reason=reason,
            asked_by=ctx.user.id,
            version=1,
        )
        row.details = {"worth": requests.effect(account, row)}
        ctx.db.add(row)
        asked += 1
    ctx.db.flush()
    return asked
