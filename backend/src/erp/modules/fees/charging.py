"""Turning a plan into what each student owes (Story 2, research R8)."""

from collections import defaultdict
from collections.abc import Collection
from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import aliased

from erp.core import idempotency
from erp.core.errors import conflict, invalid
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import SectionInfo, YearInfo
from erp.modules.audit.public import Event, record_all
from erp.modules.fees import accounts, ledger, setup
from erp.modules.fees import schemas as s
from erp.modules.fees.ledger import Account
from erp.modules.fees.models import (
    ConcessionGrant,
    FeeAmount,
    FeeEntry,
    FeeHead,
    FeeInstalment,
    OptionalFee,
)
from erp.modules.fees.rules import part
from erp.modules.students import public as students
from erp.modules.students.public import Seen

type Wanted = dict[tuple[UUID, UUID], FeeAmount]  # by fee head and instalment


class Plan:
    """What the plan of a year asks of each student."""

    def __init__(self, ctx: Context, year: YearInfo) -> None:
        self.ctx, self.year = ctx, year
        self.heads: dict[UUID, FeeHead] = {h.id: h for h in _heads(ctx, year.school_id)}
        self.instalments: dict[UUID, FeeInstalment] = {
            i.id: i for i in setup.instalments(ctx, year.id)
        }
        self.by_class: dict[UUID, list[FeeAmount]] = defaultdict(list)
        for row in setup.amounts(ctx, year.id):
            self.by_class[row.class_id].append(row)

    def chosen(self, student_ids: Collection[UUID]) -> dict[UUID, set[UUID]]:
        result: dict[UUID, set[UUID]] = defaultdict(set)
        rows = self.ctx.db.execute(
            select(OptionalFee.student_id, OptionalFee.fee_head_id).where(
                OptionalFee.student_id.in_(student_ids), OptionalFee.year_id == self.year.id
            )
        )
        for student_id, head in rows:
            result[student_id].add(head)
        return result

    def wanted(self, class_id: UUID, joined: date | None, optional: set[UUID]) -> Wanted:
        new = joined is not None and joined >= self.year.starts_on
        result = {}
        for row in self.by_class[class_id]:
            head = self.heads[row.fee_head_id]
            if head.status != "active" or head.managed_by:
                continue
            if head.applies_to == "new_students" and not new:
                continue
            if head.applies_to == "optional" and head.id not in optional:
                continue
            result[(row.fee_head_id, row.instalment_id)] = row
        return result


def _heads(ctx: Context, school_id: UUID) -> list[FeeHead]:
    return list(ctx.db.scalars(select(FeeHead).where(FeeHead.school_id == school_id)))


def _class_students(
    ctx: Context, campus_id: UUID, year: YearInfo, class_id: UUID | None
) -> dict[UUID, tuple[Seen, SectionInfo]]:
    """Students of the campus with a place in the class today, or on the nearest day of the year."""
    sections = {
        i: x
        for i, x in academics.section_ids(ctx, year.id, class_id).items()
        if x.campus_id == campus_id
    }
    day = min(max(academics.today(ctx), year.starts_on), year.ends_on)
    placed = {x.student_id: sections[x.section_id] for x in students.stays(ctx, sections, day, day)}
    return {i: (seen, placed[i]) for i, seen in students.many(ctx, placed).items()}


def _open_charges(account: Account) -> dict[tuple[UUID | None, UUID | None], ledger.Due]:
    return {
        (d.entry.fee_head_id, d.entry.instalment_id): d
        for d in account.dues
        if d.entry.kind == "charge" and d.entry.instalment_id
    }


def _charged(
    ctx: Context, plan: Plan, student_ids: Collection[UUID]
) -> dict[UUID, dict[tuple[UUID, UUID], Any]]:
    """What the students were charged by the plan of this year, without loading whole accounts."""
    row, undone = FeeEntry, aliased(FeeEntry)
    reversed_ids = select(undone.reverses_id).where(
        undone.school_id == plan.year.school_id, undone.reverses_id.is_not(None)
    )
    query = select(
        row.student_id, row.fee_head_id, row.instalment_id, row.class_id, row.amount
    ).where(
        row.school_id == plan.year.school_id,
        row.student_id.in_(student_ids),
        row.kind == "charge",
        row.instalment_id.in_(plan.instalments),
        row.id.not_in(reversed_ids),
    )
    result: dict[UUID, dict[tuple[UUID, UUID], Any]] = defaultdict(dict)
    for found in ctx.db.execute(query):
        result[found.student_id][(found.fee_head_id, found.instalment_id)] = found
    return result


def _grants(ctx: Context, ids: Collection[UUID]) -> dict[UUID, list[ConcessionGrant]]:
    result: dict[UUID, list[ConcessionGrant]] = defaultdict(list)
    query = select(ConcessionGrant).where(ConcessionGrant.student_id.in_(ids))
    for row in ctx.db.scalars(query.order_by(ConcessionGrant.id)):
        result[row.student_id].append(row)
    return result


def add_charge(
    ctx: Context, account: Account, amount: int, due_on: date, grants: list[ConcessionGrant],
    **values: Any,
) -> int:  # fmt: skip
    """A charge, with the concessions that were approved for later charges. Returns what is owed."""
    entry = ledger.charge(ctx, account, amount, due_on, **values)
    owed = amount
    for grant in grants:
        matches = (grant.fee_head_id, grant.year_id) == (entry.fee_head_id, entry.year_id)
        if not matches or (grant.until and due_on > grant.until):
            continue
        less = part(amount, grant.percent) if grant.percent is not None else grant.amount or 0
        less = min(less, owed)
        if less:
            due = next(d for d in account.dues if d.entry.id == entry.id)
            ledger.concede(ctx, account, due, less, request_id=grant.request_id)
            owed -= less
    return owed


def apply(ctx: Context, campus_id: UUID, body: s.ApplyPlan) -> Any:
    """Charge everyone chosen, or no one. Nobody is charged twice (FR-004)."""
    school_id = accounts.campus_school(ctx, campus_id, "fee.charge")
    year = academics.find_year(ctx, body.year_id)
    if year.school_id != school_id:
        raise invalid("year_id", "unknown")
    if campus_id not in ctx.grants.hierarchy.active_campuses:
        raise conflict("status_conflict")
    academics.lock(ctx, school_id)
    plan = Plan(ctx, year)
    parts = set(body.instalment_ids or plan.instalments)
    if not parts <= plan.instalments.keys():
        raise invalid("instalment_ids", "unknown")
    found = _class_students(ctx, campus_id, year, body.class_id)
    if body.student_ids is not None:
        if not set(body.student_ids) <= found.keys():
            raise invalid("student_ids", "unknown")
        found = {i: found[i] for i in body.student_ids}
    students.lock(ctx, found)
    found = {
        i: x for i, x in _class_students(ctx, campus_id, year, body.class_id).items() if i in found
    }
    joined = students.joined(ctx, found, school_id)
    optional, grants = plan.chosen(found), _grants(ctx, found)
    charged, total, count, already, events = 0, 0, 0, 0, []
    all_accounts = accounts.load(ctx, [seen for seen, _ in found.values()])
    for id_, (seen, section) in found.items():
        account = all_accounts[id_]
        existing = _open_charges(account)
        amount = 0
        for key, row in plan.wanted(section.class_id, joined.get(id_), optional[id_]).items():
            instalment = plan.instalments[row.instalment_id]
            if row.instalment_id not in parts:
                continue
            # Who joins later is not charged for what was due before, unless staff ask for it.
            if body.instalment_ids is None and instalment.due_on < joined.get(id_, date.min):
                continue
            if key in existing:
                already += 1
                continue
            add_charge(ctx, account, row.amount, instalment.due_on, grants[id_],
                       fee_head_id=row.fee_head_id, instalment_id=row.instalment_id,
                       year_id=year.id, class_id=section.class_id)  # fmt: skip
            amount += row.amount
            charged += 1
        if amount:
            count += 1
            total += amount
            new = {"year": year.name, "amount": amount, "balance": account.balance}
            events.append(_event(seen, "fee.charged", new))
    ledger.save(ctx, all_accounts.values())
    record_all(ctx.db, ctx.actor, events)
    if body.preview:
        ctx.db.rollback()
    return {
        "saved": not body.preview,
        "students": count,
        "charges": charged,
        "total": total,
        "already_charged": already,
    }


def _event(seen: Seen, action: str, new: dict[str, Any], old: Any = None) -> Event:
    place = seen.admission
    return Event(
        action, "success", "student", seen.student.id, place.school_id, place.campus_id,
        old=old, new=new, person=seen.name,
    )  # fmt: skip


def mismatches(ctx: Context, campus_id: UUID, year_id: UUID) -> Any:
    """Where charges and plan differ. Staff decide what to do (FR-006)."""
    school_id = accounts.campus_school(ctx, campus_id, "fee.view")
    year = academics.find_year(ctx, year_id)
    if year.school_id != school_id:
        raise invalid("year_id", "unknown")
    plan = Plan(ctx, year)
    found = _class_students(ctx, campus_id, year, None)
    joined, optional = students.joined(ctx, found, school_id), plan.chosen(found)
    charged = _charged(ctx, plan, found)
    result = []
    for id_, (seen, section) in found.items():
        charges = {k: v for k, v in charged[id_].items() if not plan.heads[k[0]].managed_by}
        wanted = plan.wanted(section.class_id, joined.get(id_), optional[id_])
        first = joined.get(id_, date.min)
        due = {
            k: r
            for k, r in wanted.items()
            if k in charges or plan.instalments[r.instalment_id].due_on >= first
        }
        kind = _difference(plan, section, charges, due)
        if kind:
            result.append(
                {
                    "student_id": id_,
                    "full_name": seen.name,
                    "class_name": section.label,
                    "kind": kind,
                    "charged": sum(c.amount for c in charges.values()),
                    "planned": sum(r.amount for r in due.values()),
                }
            )
    return result


def _difference(
    plan: Plan, section: SectionInfo, charges: dict[tuple[UUID, UUID], Any], wanted: Wanted
) -> str | None:
    if any(c.class_id != section.class_id for c in charges.values()):
        return "other_class"
    extra, missing = charges.keys() - wanted.keys(), wanted.keys() - charges.keys()
    changed = {head for head, _ in extra | missing}
    if changed and all(plan.heads[h].applies_to == "optional" for h in changed):
        return "optional_changed"
    if missing:
        return "not_charged"
    if extra or any(charges[k].amount != r.amount for k, r in wanted.items()):
        return "plan_changed"
    return None


def set_optional(ctx: Context, student_id: UUID, body: s.OptionalFeesUpdate) -> Any:
    """Choose optional fees. Charging stays a separate, visible step."""
    seen, account = accounts.change(ctx, student_id, "fee.charge")
    year = academics.find_year(ctx, body.year_id)
    known = {
        h.id: h.name
        for h in _heads(ctx, account.school_id)
        if h.applies_to == "optional" and h.status == "active" and not h.managed_by
    }
    if year.school_id != account.school_id:
        raise invalid("year_id", "unknown")
    if not set(body.fee_head_ids) <= known.keys():
        raise invalid("fee_head_ids", "unknown")
    row = OptionalFee
    ctx.db.execute(delete(row).where(row.student_id == student_id, row.year_id == year.id))
    ctx.db.add_all(
        row(
            organization_id=ctx.organization.id,
            student_id=student_id,
            year_id=year.id,
            fee_head_id=head,
            school_id=account.school_id,
        )
        for head in body.fee_head_ids
    )
    ctx.db.flush()
    new = {"year": year.name, "fee_heads": sorted(known[h] for h in body.fee_head_ids)}
    ctx.record(_event(seen, "fee.optional_changed", new))
    return accounts.describe(ctx, seen, account)


def add_single(ctx: Context, student_id: UUID, key: str, body: s.SingleCharge) -> Any:
    """One charge for one student, such as for a lost book (FR-005)."""
    seen, account = accounts.change(ctx, student_id, "fee.charge")
    asked = {"student": str(student_id), **body.model_dump(mode="json")}
    if idempotency.previous(ctx.db, "addSingleCharge", key, asked):
        return accounts.describe(ctx, seen, account)
    year = academics.find_year(ctx, body.year_id)
    if year.school_id != account.school_id:
        raise invalid("year_id", "unknown")
    heads = {h.id for h in _heads(ctx, account.school_id) if h.status == "active"}
    if body.fee_head_id not in heads:
        raise invalid("fee_head_id", "unknown")
    place = students.place_of(ctx, [seen]).get(student_id)
    entry = ledger.charge(
        ctx,
        account,
        body.amount,
        body.due_on,
        fee_head_id=body.fee_head_id,
        year_id=year.id,
        class_id=place.class_id if place else None,
        reason=body.reason,
    )
    ledger.save(ctx, [account])
    idempotency.remember(ctx.db, "addSingleCharge", key, asked, entry.id)
    new = {"amount": body.amount, "balance": account.balance, "reason": body.reason}
    ctx.record(_event(seen, "fee.charged", {**new, "year": year.name}))
    return accounts.describe(ctx, seen, account)
