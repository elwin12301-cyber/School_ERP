"""Loans, returns, renewals and the queue of reservations (stories 2 and 4)."""

from collections.abc import Iterable
from datetime import datetime, time, timedelta
from typing import Any
from uuid import UUID, uuid7
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from erp.core import clock, events, jobs
from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context, unattended_context
from erp.modules.academics import public as academics
from erp.modules.library import borrowers, fines, reach
from erp.modules.library import schemas as s
from erp.modules.library.models import (
    LIVE,
    Charge,
    Copy,
    Loan,
    LoanChange,
    Reservation,
    Settings,
    Title,
)

DAY_KIND = "library_day"


def _rule(settings: Settings, kind: str) -> dict[str, Any]:
    return dict(settings.students if kind == "student" else settings.staff)


def loans_shown(ctx: Context, school_id: UUID, rows: Iterable[Loan]) -> list[dict[str, Any]]:
    rows = list(rows)
    people = borrowers.load(ctx, school_id, [borrowers.key_of(r) for r in rows])
    query = (
        select(Copy.id, Copy.number, Title.name)
        .join(Title, Title.id == Copy.title_id)
        .where(Copy.id.in_([r.copy_id for r in rows]))
    )
    copies = {i: (number, name) for i, number, name in ctx.db.execute(query)}
    today = academics.today(ctx)
    names = ("id", "copy_id", "lent_on", "due_on", "renewals", "returned_on", "version")
    return [
        {
            **{n: getattr(r, n) for n in names},
            "number": copies[r.copy_id][0],
            "title": copies[r.copy_id][1],
            "borrower": people[borrowers.key_of(r)].shown(),
            "overdue": r.returned_on is None and r.due_on < today,
        }
        for r in rows
    ]


def open_loans(ctx: Context, school_id: UUID, key: borrowers.Key) -> list[Loan]:
    column = Loan.student_id if key[0] == "student" else Loan.staff_id
    query = select(Loan).where(
        Loan.school_id == school_id, column == key[1], Loan.returned_on.is_(None)
    )
    return list(ctx.db.scalars(query.order_by(Loan.due_on)))


def loans(ctx: Context, campus_id: UUID, show: str | None) -> dict[str, Any]:
    school_id = reach.campus(ctx, campus_id, reach.LEND)
    query = select(Loan).where(Loan.campus_id == campus_id, Loan.returned_on.is_(None))
    if show == "overdue":
        query = query.where(Loan.due_on < academics.today(ctx))
    rows = list(ctx.db.scalars(query.order_by(Loan.due_on, Loan.id).limit(500)))
    shown = loans_shown(ctx, school_id, rows)
    if show == "left":
        shown = [x for x in shown if x["borrower"]["left"]]
    return {"items": shown}


def _copy_by_number(ctx: Context, school_id: UUID, campus_id: UUID, number: str) -> Copy:
    query = select(Copy).where(
        Copy.school_id == school_id,
        Copy.campus_id == campus_id,
        func.lower(Copy.number) == number.lower(),
    )
    row = ctx.db.scalars(query.with_for_update()).one_or_none()
    if row is None:
        raise invalid("number", "unknown")
    return row


def borrower_here(
    ctx: Context, school_id: UUID, campus_id: UUID, key: borrowers.Key
) -> borrowers.Borrower:
    found = borrowers.load(ctx, school_id, [key]).get(key)
    if found is None or found.campus_id != campus_id:
        raise invalid(f"{key[0]}_id", "unknown")
    return found


def change_note(
    ctx: Context, loan: Loan, what: str, reason: str, earlier: str | None = None
) -> None:
    ctx.db.add(
        LoanChange(
            id=uuid7(),
            organization_id=ctx.organization.id,
            loan_id=loan.id,
            what=what,
            earlier=earlier,
            reason=reason,
            by=ctx.user.id,
        )
    )


def lend(ctx: Context, campus_id: UUID, body: s.LibraryLend) -> dict[str, Any]:
    school_id = reach.campus(ctx, campus_id, reach.LEND, change=True)
    settings = reach.settings(ctx, school_id)
    key = borrowers.asked(body.student_id, body.staff_id)
    copy = _copy_by_number(ctx, school_id, campus_id, body.number)
    who = borrower_here(ctx, school_id, campus_id, key)
    if who.left:
        raise invalid(f"{key[0]}_id", "left")
    request = _request(ctx, copy.title_id, campus_id, key)
    held_for_them = copy.state == "held" and request is not None and request.copy_id == copy.id
    if copy.state != "available" and not held_for_them:
        raise conflict("not_available")
    today = academics.today(ctx)
    rule = _rule(settings, key[0])
    held = open_loans(ctx, school_id, key)
    against = len(held) >= rule["books"] or any(x.due_on < today for x in held)
    if against and not body.reason:
        raise conflict("limit_reached")
    loan = Loan(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=school_id,
        campus_id=campus_id,
        copy_id=copy.id,
        lent_on=today,
        due_on=today + timedelta(days=rule["days"]),
        renewals=0,
        version=1,
        **borrowers.columns(key),
    )
    ctx.db.add(loan)
    try:
        ctx.db.flush()
    except IntegrityError:
        raise conflict("not_available") from None
    if against and body.reason:
        change_note(ctx, loan, "over_limit", body.reason)
    copy.state = "on_loan"
    copy.version += 1
    if request is not None:
        spare = request.copy_id if request.copy_id != copy.id else None
        request.state, request.copy_id, request.held_until = "done", None, None
        ctx.db.flush()
        if spare:
            other = ctx.db.get(Copy, spare)
            if other and other.state == "held":
                shelve(ctx, other)
    ctx.db.flush()
    reach.record(
        ctx, "library_loan.lent", school_id, campus_id, number=copy.number,
        reason=body.reason if against else None,
    )  # fmt: skip
    return loans_shown(ctx, school_id, [loan])[0]


def _request(
    ctx: Context, title_id: UUID, campus_id: UUID, key: borrowers.Key
) -> Reservation | None:
    column = Reservation.student_id if key[0] == "student" else Reservation.staff_id
    query = select(Reservation).where(
        Reservation.title_id == title_id,
        Reservation.campus_id == campus_id,
        column == key[1],
        Reservation.state.in_(LIVE),
    )
    return ctx.db.scalars(query).one_or_none()


def shelve(ctx: Context, copy: Copy) -> Reservation | None:
    """A copy is back: hold it for the first who waits, or put it on the shelf."""
    query = (
        select(Reservation)
        .where(
            Reservation.title_id == copy.title_id,
            Reservation.campus_id == copy.campus_id,
            Reservation.state == "waiting",
        )
        .order_by(Reservation.id)
        .with_for_update()
    )
    waiting = list(ctx.db.scalars(query))
    people = borrowers.load(ctx, copy.school_id, [borrowers.key_of(r) for r in waiting])
    first = None
    for row in waiting:
        who = people.get(borrowers.key_of(row))
        if who is None or who.left:
            row.state = "cancelled"
            continue
        first = row
        break
    copy.version += 1
    if first is None:
        copy.state = "available"
    else:
        settings = reach.settings(ctx, copy.school_id)
        copy.state = "held"
        first.state, first.copy_id = "ready", copy.id
        first.held_until = academics.today(ctx) + timedelta(days=settings.hold_days)
        events.report(ctx.db, "book_ready", school_id=copy.school_id, reservation_id=first.id)
    ctx.db.flush()
    return first


def _last_loan(ctx: Context, copy_id: UUID) -> Loan | None:
    query = select(Loan).where(Loan.copy_id == copy_id).order_by(Loan.id.desc()).limit(1)
    return ctx.db.scalars(query.with_for_update()).one_or_none()


def give_back(ctx: Context, campus_id: UUID, body: s.LibraryReturn) -> dict[str, Any]:
    school_id = reach.campus(ctx, campus_id, reach.LEND, change=True)
    copy = _copy_by_number(ctx, school_id, campus_id, body.number)
    loan = _last_loan(ctx, copy.id)
    charge = None
    if loan is not None and loan.returned_on is None:
        today = academics.today(ctx)
        loan.returned_on, loan.ended_as = today, "returned"
        loan.version += 1
        charge = fines.late(ctx, loan, today)
    elif loan is None or copy.state != "lost":
        raise conflict("not_available")
    copy.reason = None
    held = shelve(ctx, copy)
    reach.record(ctx, "library_loan.returned", school_id, campus_id, number=copy.number)
    waiting_for = None
    if held is not None:
        key = borrowers.key_of(held)
        waiting_for = borrowers.load(ctx, school_id, [key])[key].shown()
    return {
        "loan": loans_shown(ctx, school_id, [loan])[0],
        "charge": fines.shown(ctx, school_id, [charge])[0] if charge else None,
        "held_for": waiting_for,
    }


def find_loan(ctx: Context, loan_id: UUID, version: int) -> Loan:
    query = select(Loan).where(Loan.id == loan_id).with_for_update()
    loan = ctx.db.scalars(query).one_or_none()
    if loan is None:
        raise not_found()
    reach.campus(ctx, loan.campus_id, reach.LEND, change=True)
    if loan.version != version:
        raise conflict("changed")
    return loan


def renew(ctx: Context, loan_id: UUID, body: s.LibraryRenew) -> dict[str, Any]:
    loan = find_loan(ctx, loan_id, body.version)
    settings = reach.settings(ctx, loan.school_id)
    rule = _rule(settings, borrowers.key_of(loan)[0])
    copy = ctx.db.get(Copy, loan.copy_id)
    if copy is None:
        raise not_found()
    waiting = ctx.db.scalar(
        select(Reservation.id)
        .where(
            Reservation.title_id == copy.title_id,
            Reservation.campus_id == loan.campus_id,
            Reservation.state == "waiting",
        )
        .limit(1)
    )
    today = academics.today(ctx)
    late = loan.due_on < today
    if loan.returned_on or late or waiting or loan.renewals >= rule["renewals"]:
        raise conflict("no_renewal")
    loan.due_on = max(loan.due_on, today + timedelta(days=rule["days"]))
    loan.renewals += 1
    loan.version += 1
    ctx.db.flush()
    reach.record(ctx, "library_loan.renewed", loan.school_id, loan.campus_id, number=copy.number)
    return loans_shown(ctx, loan.school_id, [loan])[0]


def correct(ctx: Context, loan_id: UUID, body: s.LibraryLoanCorrection) -> dict[str, Any]:
    loan = find_loan(ctx, loan_id, body.version)
    if loan.returned_on or body.due_on < loan.lent_on:
        raise invalid("due_on", "invalid")
    change_note(ctx, loan, "due_on", body.reason, loan.due_on.isoformat())
    loan.due_on = body.due_on
    loan.version += 1
    ctx.db.flush()
    copy = ctx.db.get(Copy, loan.copy_id)
    if copy is None:
        raise not_found()
    reach.record(
        ctx, "library_loan.corrected", loan.school_id, loan.campus_id, number=copy.number,
        reason=body.reason,
    )  # fmt: skip
    return loans_shown(ctx, loan.school_id, [loan])[0]


def problem(ctx: Context, loan_id: UUID, body: s.LibraryProblem) -> dict[str, Any]:
    loan = find_loan(ctx, loan_id, body.version)
    if loan.returned_on:
        raise conflict("status_conflict")
    copy = ctx.db.scalars(select(Copy).where(Copy.id == loan.copy_id).with_for_update()).one()
    amount = body.amount if body.amount is not None else copy.price
    if amount is None:
        raise invalid("amount", "required")
    today = academics.today(ctx)
    loan.returned_on, loan.ended_as = today, body.kind
    loan.version += 1
    change_note(ctx, loan, body.kind, body.reason)
    copy.state, copy.reason = body.kind, body.reason
    copy.version += 1
    ctx.db.flush()
    charge = fines.make(ctx, loan, body.kind, amount, today) if amount else None
    reach.record(
        ctx, "library_copy.changed", loan.school_id, loan.campus_id, number=copy.number,
        state=body.kind, reason=body.reason,
    )  # fmt: skip
    return {
        "loan": loans_shown(ctx, loan.school_id, [loan])[0],
        "charge": fines.shown(ctx, loan.school_id, [charge])[0] if charge else None,
        "held_for": None,
    }


def card(ctx: Context, campus_id: UUID, body: s.LibraryWho) -> dict[str, Any]:
    school_id = reach.campus(ctx, campus_id, reach.LEND)
    key = borrowers.asked(body.student_id, body.staff_id)
    who = borrower_here(ctx, school_id, campus_id, key)
    column = Loan.student_id if key[0] == "student" else Loan.staff_id
    query = (
        select(Charge)
        .join(Loan, Loan.id == Charge.loan_id)
        .where(Charge.school_id == school_id, column == key[1])
        .order_by(Charge.id.desc())
    )
    owed = fines.shown(ctx, school_id, ctx.db.scalars(query))
    wanted = Reservation.student_id if key[0] == "student" else Reservation.staff_id
    asked = select(Reservation).where(
        Reservation.school_id == school_id, wanted == key[1], Reservation.state.in_(LIVE)
    )
    return {
        "borrower": who.shown(),
        "limit": _rule(reach.settings(ctx, school_id), key[0])["books"],
        "loans": loans_shown(ctx, school_id, open_loans(ctx, school_id, key)),
        "charges": [c for c in owed if c["state"] not in ("paid", "waived")],
        "reservations": holds_shown(ctx, school_id, ctx.db.scalars(asked)),
    }


# Reservations


def holds_shown(ctx: Context, school_id: UUID, rows: Iterable[Reservation]) -> list[dict[str, Any]]:
    rows = list(rows)
    people = borrowers.load(ctx, school_id, [borrowers.key_of(r) for r in rows])
    query = select(Title.id, Title.name).where(Title.id.in_([r.title_id for r in rows]))
    names = {i: n for i, n in ctx.db.execute(query)}
    numbers_query = select(Copy.id, Copy.number).where(
        Copy.id.in_([r.copy_id for r in rows if r.copy_id])
    )
    numbers = {i: n for i, n in ctx.db.execute(numbers_query)}
    return [
        {
            "id": r.id,
            "title_id": r.title_id,
            "title": names[r.title_id],
            "borrower": people[borrowers.key_of(r)].shown(),
            "asked_on": r.asked_on,
            "state": r.state,
            "held_until": r.held_until,
            "number": numbers.get(r.copy_id) if r.copy_id else None,
        }
        for r in rows
    ]


def reservations(ctx: Context, campus_id: UUID) -> dict[str, Any]:
    school_id = reach.campus(ctx, campus_id, reach.LEND)
    query = select(Reservation).where(
        Reservation.campus_id == campus_id, Reservation.state.in_(LIVE)
    )
    rows = ctx.db.scalars(query.order_by(Reservation.id))
    return {"items": holds_shown(ctx, school_id, rows)}


def place_request(
    ctx: Context, school_id: UUID, campus_id: UUID, title_id: UUID, key: borrowers.Key
) -> Reservation:
    """Only when every copy at the campus is out."""
    title = ctx.db.scalars(
        select(Title).where(Title.id == title_id, Title.school_id == school_id).with_for_update()
    ).one_or_none()
    if title is None:
        raise invalid("title_id", "unknown")
    query = select(Copy.state).where(Copy.title_id == title_id, Copy.campus_id == campus_id)
    states = set(ctx.db.scalars(query))
    if "available" in states:
        raise invalid("title_id", "available")
    if not states & {"on_loan", "held"}:
        raise invalid("title_id", "no_copies")
    if _request(ctx, title_id, campus_id, key) is not None:
        raise conflict("already_reserved")
    if any(
        ctx.db.scalar(select(Copy.title_id).where(Copy.id == x.copy_id)) == title_id
        for x in open_loans(ctx, school_id, key)
    ):
        raise invalid("title_id", "has_it")
    row = Reservation(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=school_id,
        campus_id=campus_id,
        title_id=title_id,
        asked_on=academics.today(ctx),
        state="waiting",
        **borrowers.columns(key),
    )
    ctx.db.add(row)
    ctx.db.flush()
    return row


def reserve(ctx: Context, campus_id: UUID, body: s.LibraryReserve) -> dict[str, Any]:
    school_id = reach.campus(ctx, campus_id, reach.LEND, change=True)
    key = borrowers.asked(body.student_id, body.staff_id)
    if borrower_here(ctx, school_id, campus_id, key).left:
        raise invalid(f"{key[0]}_id", "left")
    row = place_request(ctx, school_id, campus_id, body.title_id, key)
    reach.record(ctx, "library_reservation.made", school_id, campus_id)
    return holds_shown(ctx, school_id, [row])[0]


def end_request(ctx: Context, row: Reservation, state: str) -> None:
    """A held copy passes to the next person."""
    held = ctx.db.get(Copy, row.copy_id) if row.copy_id else None
    row.state, row.copy_id, row.held_until = state, None, None
    ctx.db.flush()
    if held is not None and held.state == "held":
        shelve(ctx, held)


def cancel(ctx: Context, reservation_id: UUID) -> None:
    query = select(Reservation).where(Reservation.id == reservation_id).with_for_update()
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    school_id = reach.campus(ctx, row.campus_id, reach.LEND, change=True)
    if row.state not in LIVE:
        raise conflict("status_conflict")
    end_request(ctx, row, "cancelled")
    reach.record(ctx, "library_reservation.cancelled", school_id, row.campus_id)


# The daily job


def plan_day(db: Session, zone: str, school_id: UUID, after: datetime) -> None:
    """Every morning at nine, by the organization's clock."""
    local = after.astimezone(ZoneInfo(zone))
    when = datetime.combine(local.date(), time(9), local.tzinfo)
    if when <= local:
        when += timedelta(days=1)
    day = when.date().isoformat()
    jobs.enqueue(
        db,
        DAY_KIND,
        {"school_id": str(school_id), "day": day},
        key=f"{DAY_KIND}:{school_id}:{day}",
        after=when,
    )


@jobs.handler(DAY_KIND)
def day_job(db: Session, payload: dict[str, Any]) -> None:
    """Lapsed holds pass on; books due tomorrow or overdue since today are reported once."""
    ctx = unattended_context(db, "library.day", "Library")
    school_id, today = UUID(payload["school_id"]), academics.today(ctx)
    if not reach.settings(ctx, school_id).enabled:
        return
    lapsed = select(Reservation).where(
        Reservation.school_id == school_id,
        Reservation.state == "ready",
        Reservation.held_until < today,
    )
    for row in list(db.scalars(lapsed.with_for_update())):
        end_request(ctx, row, "lapsed")
    for event, due in (
        ("book_due", today + timedelta(days=1)),
        ("book_overdue", today - timedelta(days=1)),
    ):
        query = select(Loan.id).where(
            Loan.school_id == school_id, Loan.returned_on.is_(None), Loan.due_on == due
        )
        for loan_id in db.scalars(query):
            events.report(db, event, school_id=school_id, loan_id=loan_id)
    plan_day(db, ctx.organization.time_zone, school_id, clock.now())


def find(ctx: Context, campus_id: UUID, q: str) -> dict[str, Any]:
    school_id = reach.campus(ctx, campus_id, reach.LEND)
    return {"items": [b.shown() for b in borrowers.search(ctx, school_id, campus_id, q)]}
