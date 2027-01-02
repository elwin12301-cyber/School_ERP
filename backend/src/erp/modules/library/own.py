"""What staff see of themselves, and what a family sees of its child."""

from typing import Any
from uuid import UUID

from sqlalchemy import select

from erp.core.errors import invalid, not_found
from erp.core.request_context import Context
from erp.modules.hr import public as hr
from erp.modules.library import digital, fines, lending, reach
from erp.modules.library import schemas as s
from erp.modules.library.catalogue import _titles, find_titles
from erp.modules.library.models import LIVE, Charge, Loan, Reservation
from erp.modules.portal import public as portal
from erp.modules.students.public import Child

RECENT = 30


def _records(ctx: Context) -> list[tuple[UUID, UUID]]:
    return [
        (school, staff)
        for school, staff in hr.schools_of(ctx, ctx.user.id)
        if reach.settings(ctx, school).enabled
    ]


def _history(
    ctx: Context, school_id: UUID, column: Any, person: UUID
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    mine = select(Loan).where(Loan.school_id == school_id, column == person)
    loans = ctx.db.scalars(mine.order_by(Loan.returned_on.is_not(None), Loan.id.desc()))
    charges = (
        select(Charge)
        .join(Loan, Loan.id == Charge.loan_id)
        .where(Charge.school_id == school_id, column == person)
        .order_by(Charge.id.desc())
        .limit(RECENT)
    )
    return (
        lending.loans_shown(ctx, school_id, loans.fetchmany(RECENT)),
        fines.shown(ctx, school_id, ctx.db.scalars(charges)),
    )


def mine(ctx: Context) -> dict[str, Any]:
    found: dict[str, list[Any]] = {"loans": [], "charges": [], "digital": []}
    for school_id, staff_id in _records(ctx):
        loans, charges = _history(ctx, school_id, Loan.staff_id, staff_id)
        found["loans"] += loans
        found["charges"] += charges
        found["digital"] += [
            digital.item_shown(x) for x in digital.of_school(ctx, school_id) if x.staff
        ]
    return found


def my_file(ctx: Context, item_id: UUID) -> tuple[bytes, str, str]:
    return digital.file_of(ctx, item_id, {school for school, _ in _records(ctx)}, "staff")


def _child(ctx: Context, student_id: UUID) -> Child:
    child = next((c for c in portal.children(ctx) if c.student_id == student_id), None)
    if child is None:
        raise not_found()
    reach.enabled(ctx, child.school_id)
    return child


def family(ctx: Context, student_id: UUID) -> dict[str, Any]:
    child = _child(ctx, student_id)
    school_id = child.school_id
    loans, charges = _history(ctx, school_id, Loan.student_id, student_id)
    asked = select(Reservation).where(
        Reservation.school_id == school_id,
        Reservation.student_id == student_id,
        Reservation.state.in_(LIVE),
    )
    holds = lending.holds_shown(ctx, school_id, ctx.db.scalars(asked))
    return {
        "loans": [
            {k: x[k] for k in ("title", "lent_on", "due_on", "returned_on", "overdue")}
            for x in loans
        ],
        "reservations": [{k: x[k] for k in ("id", "title", "state", "held_until")} for x in holds],
        "charges": [{k: x[k] for k in ("title", "kind", "amount", "state")} for x in charges],
        "digital": [digital.item_shown(x) for x in digital.of_school(ctx, school_id) if x.families],
    }


def search(ctx: Context, student_id: UUID, q: str | None) -> dict[str, Any]:
    child = _child(ctx, student_id)
    campus_id = child.seen.admission.campus_id
    rows = find_titles(ctx, child.school_id, q)[:30]
    return {
        "items": [
            {k: x[k] for k in ("id", "name", "authors", "free")}
            for x in _titles(ctx, rows, [campus_id])
            if x["copies"]
        ]
    }


def reserve(ctx: Context, student_id: UUID, body: s.LibraryFamilyReserve) -> dict[str, Any]:
    child = _child(ctx, student_id)
    reach.open_school(ctx, child.school_id)
    campus_id = child.seen.admission.campus_id
    key = ("student", student_id)
    if lending.borrower_here(ctx, child.school_id, campus_id, key).left:
        raise invalid("title_id", "left")
    lending.place_request(ctx, child.school_id, campus_id, body.title_id, key)
    reach.record(ctx, "library_reservation.made", child.school_id, campus_id)
    return family(ctx, student_id)


def cancel(ctx: Context, student_id: UUID, reservation_id: UUID) -> None:
    child = _child(ctx, student_id)
    query = select(Reservation).where(
        Reservation.id == reservation_id,
        Reservation.student_id == student_id,
        Reservation.school_id == child.school_id,
        Reservation.state.in_(LIVE),
    )
    row = ctx.db.scalars(query.with_for_update()).one_or_none()
    if row is None:
        raise not_found()
    lending.end_request(ctx, row, "cancelled")
    reach.record(ctx, "library_reservation.cancelled", child.school_id, row.campus_id)


def family_file(ctx: Context, student_id: UUID, item_id: UUID) -> tuple[bytes, str, str]:
    child = _child(ctx, student_id)
    return digital.file_of(ctx, item_id, {child.school_id}, "families")
