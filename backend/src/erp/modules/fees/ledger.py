"""The accounts of students. The only file that adds entries and allocations (research R2, R3).

An account is the list of its entries, and its balance is their sum. Nothing here changes or deletes
a row: undoing something adds a row with the opposite amount. Whoever writes must hold the lock of
the student, taken with `students.change` or `students.lock`.
"""

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import func, select

from erp.core import clock
from erp.core.errors import conflict
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.fees.models import FeeAllocation, FeeEntry
from erp.modules.fees.rules import spread

DUES = ("charge", "late_fee")
PROVIDER = "Payment provider"  # recorded online payments, which no person enters


@dataclass
class Due:
    """A charge or late fee, with what has reduced and settled it."""

    entry: FeeEntry
    concession: int = 0  # as a positive amount
    paid: int = 0

    @property
    def left(self) -> int:
        return self.entry.amount - self.concession - self.paid


@dataclass
class Account:
    school_id: UUID
    campus_id: UUID
    student_id: UUID
    entries: list[FeeEntry] = field(default_factory=list)
    used: dict[tuple[UUID, UUID], int] = field(default_factory=lambda: defaultdict(int))

    @property
    def balance(self) -> int:
        return sum(e.amount for e in self.entries)

    @property
    def reversed_ids(self) -> set[UUID]:
        return {e.reverses_id for e in self.entries if e.reverses_id}

    def entry(self, entry_id: UUID) -> FeeEntry | None:
        return next((e for e in self.entries if e.id == entry_id), None)

    @property
    def dues(self) -> list[Due]:
        """Charges and late fees that were not reversed, oldest first."""
        gone = self.reversed_ids
        found = {e.id: Due(e) for e in self.entries if e.kind in DUES and e.id not in gone}
        for e in self.entries:
            if e.kind == "concession" and e.id not in gone and e.charge_id in found:
                found[e.charge_id].concession -= e.amount
        for (_, target), amount in self.used.items():
            if target in found:
                found[target].paid += amount
        # A late fee stands beside the charge that it belongs to.
        return sorted(
            found.values(),
            key=lambda d: (
                d.entry.due_on or d.entry.on,
                d.entry.kind,
                d.entry.recorded_at,
                d.entry.id,
            ),
        )

    @property
    def advances(self) -> list[tuple[FeeEntry, int]]:
        """Payments with money that is not used yet, oldest first."""
        gone, spent = self.reversed_ids, defaultdict[UUID, int](int)
        for (payment, _), amount in self.used.items():
            spent[payment] += amount
        rows = [
            (e, -e.amount - spent[e.id])
            for e in self.entries
            if e.kind == "payment" and e.id not in gone
        ]
        return [(e, left) for e, left in rows if left > 0]

    @property
    def advance(self) -> int:
        return sum(left for _, left in self.advances)

    def check(self) -> None:
        """What must always be true. A mistake in the program stops here, before it is saved."""
        dues = self.dues
        if any(d.left < 0 for d in dues) or any(v < 0 for v in self.used.values()):
            raise RuntimeError("an account has a negative part")
        if self.balance != sum(d.left for d in dues) - self.advance:
            raise RuntimeError("an account does not add up")


def load(ctx: Context, school_id: UUID, places: Mapping[UUID, UUID]) -> dict[UUID, Account]:
    """Accounts of students at one school. `places` gives the campus of each student."""
    accounts = {s: Account(school_id, campus, s) for s, campus in places.items()}
    own = (FeeEntry.school_id == school_id, FeeEntry.student_id.in_(places))
    query = select(FeeEntry).where(*own).order_by(FeeEntry.recorded_at, FeeEntry.id)
    for entry in ctx.db.scalars(query):
        accounts[entry.student_id].entries.append(entry)
    row = FeeAllocation
    used = select(row.student_id, row.payment_id, row.charge_id, row.amount).where(
        row.school_id == school_id, row.student_id.in_(places)
    )
    for student_id, payment, charge, amount in ctx.db.execute(used):
        accounts[student_id].used[(payment, charge)] += amount
    return accounts


def _by(ctx: Context) -> dict[str, Any]:
    """Who records a row: a person, or nobody when the answer of a payment provider causes it."""
    if ctx.current_user is None and ctx.label == PROVIDER:
        return {"recorded_by": None, "from_provider": True}
    return {"recorded_by": ctx.user.id}


def add(ctx: Context, account: Account, kind: str, amount: int, **values: Any) -> FeeEntry:
    row = FeeEntry(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=account.school_id,
        campus_id=account.campus_id,
        student_id=account.student_id,
        kind=kind,
        amount=amount,
        on=academics.today(ctx),
        recorded_at=clock.now(),
        **{"attempt": 0, **_by(ctx), **values},
    )
    ctx.db.add(row)
    account.entries.append(row)
    return row


def _allocate(ctx: Context, account: Account, payment: UUID, target: UUID, amount: int) -> None:
    if amount == 0:
        return
    ctx.db.flush()  # the entries must exist before anything refers to them
    ctx.db.add(
        FeeAllocation(
            id=uuid7(),
            organization_id=ctx.organization.id,
            school_id=account.school_id,
            student_id=account.student_id,
            payment_id=payment,
            charge_id=target,
            amount=amount,
            recorded_at=clock.now(),
            **_by(ctx),
        )
    )
    account.used[(payment, target)] += amount


def charge(ctx: Context, account: Account, amount: int, due_on: date, **values: Any) -> FeeEntry:
    """A charge of a plan has a head and an instalment, and is made once unless it was reversed."""
    head, instalment = values.get("fee_head_id"), values.get("instalment_id")
    earlier = 0
    if instalment:
        same = [
            e
            for e in account.entries
            if e.kind == "charge" and (e.fee_head_id, e.instalment_id) == (head, instalment)
        ]
        if any(e.id not in account.reversed_ids for e in same):
            raise conflict("balance_changed")
        earlier = len(same)
    return add(ctx, account, "charge", amount, due_on=due_on, attempt=earlier, **values)


def concede(ctx: Context, account: Account, due: Due, amount: int, **values: Any) -> FeeEntry:
    """Reduce a charge. If it was already paid, the money becomes an advance again."""
    if amount > due.entry.amount - due.concession:
        raise conflict("more_than_owed")
    if amount > due.left:
        release(ctx, account, due.entry.id, amount - due.left)
    return add(ctx, account, "concession", -amount, charge_id=due.entry.id, **values)


def release(ctx: Context, account: Account, target: UUID, amount: int | None = None) -> None:
    """Take money back from a charge, the latest first. Without an amount, all of it."""
    for (payment, charge_id), used in reversed(list(account.used.items())):
        if charge_id != target or used == 0 or amount == 0:
            continue
        back = used if amount is None else min(used, amount)
        _allocate(ctx, account, payment, target, -back)
        amount = None if amount is None else amount - back


def settle(
    ctx: Context, account: Account, payment: FeeEntry, chosen: Sequence[tuple[UUID, int]] | None
) -> list[tuple[Due, int]]:
    """Use the free money of a payment for the chosen dues, or for the oldest. The rest stays."""
    free = next((left for e, left in account.advances if e.id == payment.id), 0)
    dues = {d.entry.id: d for d in account.dues}
    if chosen is None:
        open_ = [d for d in dues.values() if d.left > 0]
        parts, _ = spread(free, [d.left for d in open_])
        wanted = [(d, p) for d, p in zip(open_, parts, strict=True) if p]
    else:
        wanted = []
        for target, amount in chosen:
            due = dues.get(target)
            if due is None or amount > due.left:
                raise conflict("more_than_owed")
            wanted.append((due, amount))
        if len({d.entry.id for d, _ in wanted}) != len(wanted):
            raise conflict("more_than_owed")
    if sum(a for _, a in wanted) > free:
        raise conflict("more_than_advance")
    for due, amount in wanted:
        _allocate(ctx, account, payment.id, due.entry.id, amount)
    return wanted


def use_advance(
    ctx: Context, account: Account, amount: int, chosen: Sequence[tuple[UUID, int]] | None
) -> None:
    """Use money of earlier payments for dues, oldest first unless chosen."""
    if amount > account.advance:
        raise conflict("more_than_advance")
    if chosen is None:
        open_ = [d for d in account.dues if d.left > 0]
        parts, rest = spread(amount, [d.left for d in open_])
        if rest:
            raise conflict("more_than_owed")
        chosen = [(d.entry.id, p) for d, p in zip(open_, parts, strict=True) if p]
    if sum(a for _, a in chosen) != amount:
        raise conflict("more_than_owed")
    for target, wanted in chosen:
        while wanted:
            payment, free = account.advances[0]
            part = min(free, wanted)
            settle(ctx, account, payment, [(target, part)])
            wanted -= part


def at_the_office(account: Account, amount: int) -> list[tuple[FeeEntry, int]]:
    """The free money that may be given back at the office. Refuses when it is not enough."""
    if amount > account.advance:
        raise conflict("more_than_advance")
    office = [(e, free) for e, free in account.advances if e.method != "online"]
    if amount > sum(free for _, free in office):
        raise conflict("use_refund")
    return office


def refund(ctx: Context, account: Account, amount: int, **values: Any) -> FeeEntry:
    """Money given back at the office, only from what is not used for dues.

    Money that was paid online goes back the way it came (feature 007, research R9).
    """
    office = at_the_office(account, amount)
    row = add(ctx, account, "refund", amount, **values)
    left = amount
    for payment, free in office:
        part = min(free, left)
        _allocate(ctx, account, payment.id, row.id, part)
        left -= part
    return row


def reverse(ctx: Context, account: Account, entry: FeeEntry, **values: Any) -> FeeEntry:
    """Cancel an entry. Both stay visible, and what depended on it is released first."""
    if entry.kind in ("reversal", "refund") or entry.id in account.reversed_ids:
        raise conflict("already_decided")
    if entry.method == "online":  # the money really arrived
        raise conflict("use_refund")
    if entry.kind == "payment":
        for (payment, target), used in list(account.used.items()):
            if payment == entry.id and used:
                kind = account.entry(target)
                if kind and kind.kind == "refund":  # that money has already left the school
                    raise conflict("more_than_advance")
                _allocate(ctx, account, payment, target, -used)
    elif entry.kind in DUES:
        release(ctx, account, entry.id)
        gone = account.reversed_ids
        for other in list(account.entries):
            depends = other.charge_id == entry.id and other.id not in gone
            if depends and other.kind in ("concession", "late_fee"):
                reverse(ctx, account, other, **values)
    return add(ctx, account, "reversal", -entry.amount, reverses_id=entry.id, **values)


def not_returned(account: Account, payment: FeeEntry) -> int:
    """What is left of an online payment after refunds and chargebacks."""
    refunds = {e.id for e in account.entries if e.kind == "refund"}
    gone = sum(
        a for (p, target), a in account.used.items() if p == payment.id and target in refunds
    )
    return -payment.amount - gone


def returnable(account: Account, payment: FeeEntry) -> int:
    """The most that can go back by the provider."""
    return min(account.advance, not_returned(account, payment))


def _take_out(
    ctx: Context, account: Account, payment: FeeEntry, amount: int, **values: Any
) -> FeeEntry:
    """A refund entry paid from one payment. Needs that much of it to be free."""
    row = add(ctx, account, "refund", amount, method="online", **values)
    _allocate(ctx, account, payment.id, row.id, amount)
    return row


def _free(account: Account, payment: FeeEntry) -> int:
    return next((left for e, left in account.advances if e.id == payment.id), 0)


def _used_for_dues(account: Account, payment: FeeEntry) -> list[tuple[UUID, int]]:
    """Dues paid with a payment, the latest first."""
    dues = {d.entry.id for d in account.dues}
    return [
        (target, amount)
        for (p, target), amount in reversed(list(account.used.items()))
        if p == payment.id and target in dues and amount > 0
    ]


def refund_online(
    ctx: Context, account: Account, payment: FeeEntry, amount: int, **values: Any
) -> FeeEntry:
    """Money that the provider will return. Dues paid with it are moved to other free money."""
    if amount > returnable(account, payment):
        raise conflict("more_than_advance")
    for target, used in _used_for_dues(account, payment):
        needed = min(used, amount - _free(account, payment))
        if needed <= 0:
            break
        _allocate(ctx, account, payment.id, target, -needed)
        for other, free in account.advances:
            part = min(free, needed)
            if other.id != payment.id and part:
                _allocate(ctx, account, other.id, target, part)
                needed -= part
    return _take_out(ctx, account, payment, amount, **values)


def charge_back(
    ctx: Context, account: Account, payment: FeeEntry, amount: int, **values: Any
) -> FeeEntry:
    """Money that the bank took back from the school. Dues paid with it are open again."""
    for target, used in _used_for_dues(account, payment):
        needed = min(used, amount - _free(account, payment))
        if needed <= 0:
            break
        _allocate(ctx, account, payment.id, target, -needed)
    return _take_out(ctx, account, payment, amount, **values)


def undo_return(ctx: Context, account: Account, entry: FeeEntry, **values: Any) -> FeeEntry:
    """The provider refused a refund, or the school won a dispute. The money is an advance again."""
    if entry.id in account.reversed_ids:
        raise conflict("already_decided")
    release(ctx, account, entry.id)
    return add(ctx, account, "reversal", -entry.amount, reverses_id=entry.id, **values)


def save(ctx: Context, accounts: Iterable[Account]) -> None:
    for account in accounts:
        account.check()
    ctx.db.flush()


def balances(ctx: Context, school_id: UUID) -> dict[UUID, int]:
    """Students of a school who owe something, with their balance."""
    row, total = FeeEntry, func.sum(FeeEntry.amount)
    rows = ctx.db.execute(
        select(row.student_id, total)
        .where(row.school_id == school_id)
        .group_by(row.student_id)
        .having(total > 0)
    )
    return {student_id: int(amount) for student_id, amount in rows}
