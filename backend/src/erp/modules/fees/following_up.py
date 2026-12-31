"""Overdue dues and calls about them (Story 4)."""

from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import func, select

from erp.adapters import spreadsheet
from erp.core import clock
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.access import public as access
from erp.modules.audit.public import Event
from erp.modules.fees import accounts, ledger
from erp.modules.fees import schemas as s
from erp.modules.fees.models import FeeAllocation, FeeEntry, FeeFollowUp
from erp.modules.identity import public as identity
from erp.modules.students import public as students


def _overdue(ctx: Context, school_id: UUID, candidates: set[UUID]) -> dict[UUID, tuple[int, Any]]:
    """Overdue amount and oldest due date of each student, worked out by the database."""
    now, charge, less = academics.today(ctx), FeeEntry, FeeEntry.__table__.alias("less")
    back, undone = FeeEntry.__table__.alias("back"), FeeEntry.__table__.alias("undone")
    conceded = (
        select(less.c.charge_id, func.sum(-less.c.amount).label("amount"))
        .where(
            less.c.kind == "concession",
            less.c.school_id == school_id,
            less.c.student_id.in_(candidates),
            ~select(undone.c.id).where(undone.c.reverses_id == less.c.id).exists(),
        )
        .group_by(less.c.charge_id)
        .subquery()
    )
    used = FeeAllocation
    paid = (
        select(used.charge_id, func.sum(used.amount).label("amount"))
        .where(used.school_id == school_id, used.student_id.in_(candidates))
        .group_by(used.charge_id)
        .subquery()
    )
    left = (
        charge.amount - func.coalesce(conceded.c.amount, 0) - func.coalesce(paid.c.amount, 0)
    ).label("left")
    rows = (
        select(charge.student_id, charge.due_on, left)
        .outerjoin(conceded, conceded.c.charge_id == charge.id)
        .outerjoin(paid, paid.c.charge_id == charge.id)
        .where(
            charge.school_id == school_id,
            charge.kind.in_(ledger.DUES),
            charge.student_id.in_(candidates),
            charge.due_on < now,
            ~select(back.c.id).where(back.c.reverses_id == charge.id).exists(),
        )
        .subquery()
    )
    found = ctx.db.execute(
        select(rows.c.student_id, func.sum(rows.c.left), func.min(rows.c.due_on))
        .where(rows.c.left > 0)
        .group_by(rows.c.student_id)
    )
    return {student_id: (int(amount), oldest) for student_id, amount, oldest in found}


def overdue(ctx: Context, campus_id: UUID, class_id: UUID | None = None) -> Any:
    school_id = accounts.campus_school(ctx, campus_id, "fee.view")
    # Whoever owes nothing at all is left out first (research R3).
    owing = ledger.balances(ctx, school_id)
    late = _overdue(ctx, school_id, set(owing))
    seen = {
        i: x
        for i, x in students.many(ctx, late).items()
        if x.admission.school_id == school_id and x.admission.campus_id == campus_id
    }
    places = students.place_of(ctx, list(seen.values()))
    if class_id:
        seen = {i: x for i, x in seen.items() if i in places and places[i].class_id == class_id}
    contacts = students.contacts_of(ctx, list(seen.values()))
    notes = _latest(ctx, school_id, set(seen))
    rows = []
    for id_, x in seen.items():
        place, note = places.get(id_), notes.get(id_)
        rows.append(
            {
                "student_id": id_,
                "full_name": x.name,
                "class_name": place.class_name if place else None,
                "section_name": place.name if place else None,
                "overdue": late[id_][0],
                "balance": owing[id_],
                "oldest_due_on": late[id_][1],
                "main_contact": contacts.get(id_),
                "last_note": (note.note or note.result.replace("_", " ")) if note else None,
                "promised_on": note.promised_on if note else None,
            }
        )
    rows.sort(key=lambda r: (r["oldest_due_on"], r["full_name"]))
    return {
        "on": academics.today(ctx),
        "total": sum(r["overdue"] for r in rows),
        "students": rows,
    }


def _latest(ctx: Context, school_id: UUID, ids: set[UUID]) -> dict[UUID, FeeFollowUp]:
    row = FeeFollowUp
    query = select(row).where(row.school_id == school_id, row.student_id.in_(ids))
    return {r.student_id: r for r in ctx.db.scalars(query.order_by(row.recorded_at, row.id))}


def download(ctx: Context, campus_id: UUID, class_id: UUID | None = None) -> bytes:
    school_id = accounts.campus_school(ctx, campus_id, "fee.export")
    ctx.require_confirmation()
    found = overdue(ctx, campus_id, class_id)
    table = [
        [
            r["full_name"],
            r["class_name"],
            r["section_name"],
            r["overdue"] / 100,
            r["balance"] / 100,
            r["oldest_due_on"],
            (r["main_contact"] or {}).get("full_name"),
            (r["main_contact"] or {}).get("phone"),
            r["promised_on"],
        ]
        for r in found["students"]
    ]
    headings = ["Name", "Class", "Section", "Overdue", "Balance", "Oldest due date"]
    headings += ["Main contact", "Phone", "Promised date"]
    new = {"kind": "overdue", "rows": len(table)}
    ctx.record(
        Event("fee_list.downloaded", "success", "school", school_id, school_id, campus_id, new=new)
    )
    return spreadsheet.write("Overdue", headings, table)


def _described(row: FeeFollowUp, by: str) -> dict[str, Any]:
    return {
        "id": row.id,
        "result": row.result,
        "note": row.note,
        "promised_on": row.promised_on,
        "by": by,
        "at": row.recorded_at,
    }


def listing(ctx: Context, student_id: UUID) -> Any:
    seen = accounts.see(ctx, student_id)
    row = FeeFollowUp
    query = select(row).where(
        row.student_id == student_id, row.school_id == seen.admission.school_id
    )
    rows = ctx.db.scalars(query.order_by(row.recorded_at.desc(), row.id.desc())).all()
    people = identity.get_users(ctx.db, {r.recorded_by for r in rows})
    return [_described(r, people[r.recorded_by].full_name) for r in rows]


def add(ctx: Context, student_id: UUID, body: s.FollowUpCreate) -> Any:
    seen = accounts.see(ctx, student_id)
    access.require(ctx.grants, "fee.collect", seen.scope)
    row = FeeFollowUp(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=seen.admission.school_id,
        student_id=student_id,
        result=body.result,
        note=body.note,
        promised_on=body.promised_on,
        recorded_by=ctx.user.id,
        recorded_at=clock.now(),
    )
    ctx.db.add(row)
    ctx.db.flush()
    students.record(ctx, seen, "fee.follow_up", new=body.model_dump())
    return _described(row, ctx.user.full_name)
