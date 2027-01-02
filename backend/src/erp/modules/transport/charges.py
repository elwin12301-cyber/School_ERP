"""What a student who rides is charged (story 3, research R2 and R3).

One charge for each instalment of the year that falls due while the student rides. The amount is
that of the dearer stop; a student who rides one way only pays the school's share of it.
"""

from collections.abc import Collection
from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import select

from erp.core.errors import conflict, invalid
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.fees import public as fees
from erp.modules.students import public as students
from erp.modules.transport import reach
from erp.modules.transport import schemas as s
from erp.modules.transport.models import Allocation, Route, Stop, StopAmount

REASON = "Transport changed"


def _year(ctx: Context, school_id: UUID, day: date) -> UUID | None:
    """The year of a day, or the next one to begin."""
    years = academics.years_of(ctx, school_id)
    return next((y.id for y in years if y.ends_on >= day), None)


def _amounts(ctx: Context, year_id: UUID) -> dict[UUID, int]:
    query = select(StopAmount.stop_id, StopAmount.amount).where(StopAmount.year_id == year_id)
    return {i: amount for i, amount in ctx.db.execute(query)}


def _expected(
    rows: Collection[Allocation],
    instalments: Collection[Any],
    amounts: dict[UUID, int],
    percent: int,
) -> dict[UUID, int]:
    """What one student should be charged for each instalment."""
    found = {}
    for instalment in instalments:
        stops: list[UUID] = []
        ways = [False, False]
        for row in rows:
            if row.starts_on > instalment.due_on:
                continue
            if row.ends_on is not None and row.ends_on < instalment.due_on:
                continue
            for index, stop_id in enumerate((row.board_stop_id, row.leave_stop_id)):
                if stop_id:
                    ways[index] = True
                    stops.append(stop_id)
        known = [amounts[i] for i in stops if i in amounts]
        if not known:
            continue
        amount = max(known)
        if not all(ways):
            amount = (amount * percent + 50) // 100
        if amount:
            found[instalment.id] = amount
    return found


def _allocations(
    ctx: Context, school_id: UUID, ids: Collection[UUID] | None = None
) -> dict[UUID, list[Allocation]]:
    query = select(Allocation).where(Allocation.school_id == school_id)
    if ids is not None:
        query = query.where(Allocation.student_id.in_(ids))
    found: dict[UUID, list[Allocation]] = {}
    for row in ctx.db.scalars(query):
        found.setdefault(row.student_id, []).append(row)
    return found


def apply(
    ctx: Context,
    school_id: UUID,
    student_id: UUID,
    since: date,
    *,
    required: Allocation | None = None,
) -> tuple[int, int]:
    """Bring one student's charges for instalments due from a day on in line.

    A charge that is no longer right is asked to be reversed; one that is missing is made.
    Returns how many were made and how many reversals were asked.
    """
    settings = reach.settings(ctx, school_id)
    head = settings.fee_head_id
    year_id = _year(ctx, school_id, max(since, academics.today(ctx)))
    if head is None or year_id is None:
        return 0, 0
    instalments = [i for i in fees.transport.instalments(ctx, year_id) if i.due_on >= since]
    amounts = _amounts(ctx, year_id)
    if required is not None and instalments:
        stops = (required.board_stop_id, required.leave_stop_id)
        if any(i and i not in amounts for i in stops):
            raise conflict("no_amount")
    rider = students.riders(ctx, [student_id], since).get(student_id)
    rows = _allocations(ctx, school_id, [student_id]).get(student_id, [])
    campus_id = rider.campus_id if rider else None
    if campus_id is None and rows:
        query = select(Route.campus_id).where(Route.id == rows[0].route_id)
        campus_id = ctx.db.scalar(query)
    if campus_id is None:
        return 0, 0
    today = academics.today(ctx)
    gone = not students.riders(ctx, [student_id], today)
    # Nothing is expected of a student who has left, from today on.
    expected = _expected(
        rows,
        [i for i in instalments if not gone or i.due_on < today],
        amounts,
        settings.one_way_percent,
    )
    standing = fees.transport.charged(ctx, school_id, head, year_id, {student_id: campus_id})
    wrong = [
        standing[(student_id, i.id)].entry_id
        for i in instalments
        if (student_id, i.id) in standing
        and standing[(student_id, i.id)].amount != expected.get(i.id)
    ]
    asked = fees.transport.ask_reversal(ctx, school_id, campus_id, student_id, wrong, REASON)
    made = fees.transport.charge(
        ctx,
        school_id,
        campus_id,
        student_id,
        head,
        year_id,
        rider.class_id if rider else None,
        expected,
    )
    return made, asked


def amounts(ctx: Context, school_id: UUID, year_id: UUID) -> dict[str, Any]:
    reach.whole_school(ctx, school_id, reach.FEES)
    if academics.find_year(ctx, year_id).school_id != school_id:
        raise invalid("year_id", "unknown")
    found = _amounts(ctx, year_id)
    query = (
        select(Stop.id, Route.name, Stop.name)
        .join(Route, Route.id == Stop.route_id)
        .where(Route.school_id == school_id, Route.status == "active", Stop.status == "active")
        .order_by(Route.name, Stop.position)
    )
    return {
        "year_id": year_id,
        "items": [
            {"stop_id": i, "route_name": route, "stop_name": stop, "amount": found.get(i)}
            for i, route, stop in ctx.db.execute(query)
        ],
    }


def save_amounts(
    ctx: Context, school_id: UUID, year_id: UUID, body: s.AmountsSave
) -> dict[str, Any]:
    reach.whole_school(ctx, school_id, reach.FEES)
    year = academics.find_year(ctx, year_id)
    if year.school_id != school_id:
        raise invalid("year_id", "unknown")
    query = select(Stop.id).join(Route, Route.id == Stop.route_id)
    stops = set(ctx.db.scalars(query.where(Route.school_id == school_id, Stop.status == "active")))
    academics.lock(ctx, school_id)
    for item in body.items:
        if item.stop_id not in stops:
            raise invalid("items", "unknown")
        row = ctx.db.get(StopAmount, (item.stop_id, year_id))
        if row is None:
            row = StopAmount(
                organization_id=ctx.organization.id, stop_id=item.stop_id, year_id=year_id
            )
            ctx.db.add(row)
        row.amount = item.amount
    ctx.db.flush()
    reach.record(ctx, "transport_amounts.saved", school_id, year=year.name, stops=len(body.items))
    return amounts(ctx, school_id, year_id)


def mismatches(ctx: Context, school_id: UUID) -> dict[str, Any]:
    settings = reach.whole_school(ctx, school_id, reach.FEES)
    head = settings.fee_head_id
    today = academics.today(ctx)
    year_id = _year(ctx, school_id, today)
    allocated = _allocations(ctx, school_id)
    if head is None or year_id is None or not allocated:
        return {"items": []}
    instalments = fees.transport.instalments(ctx, year_id)
    stop_amounts = _amounts(ctx, year_id)
    campus_of = {i: c for i, c in ctx.db.execute(select(Route.id, Route.campus_id))}
    places = {student: campus_of[rows[0].route_id] for student, rows in allocated.items()}
    standing = fees.transport.charged(ctx, school_id, head, year_id, places)
    names = students.names(ctx, places)
    placed = students.riders(ctx, places, today)
    items = []
    for student_id, rows in allocated.items():
        due = [i for i in instalments if student_id in placed or i.due_on < today]
        expected = _expected(rows, due, stop_amounts, settings.one_way_percent)
        for instalment in instalments:
            charge = standing.get((student_id, instalment.id))
            charged = charge.amount if charge else None
            if charged == expected.get(instalment.id):
                continue
            items.append(
                {
                    "student_id": student_id,
                    "full_name": names.get(student_id, ""),
                    "instalment": instalment.name,
                    "charged": charged,
                    "expected": expected.get(instalment.id),
                    "waiting_approval": bool(charge and charge.waiting),
                }
            )
    return {"items": sorted(items, key=lambda i: i["full_name"].casefold())}


def charge_again(ctx: Context, school_id: UUID, body: s.ChargeAgain) -> dict[str, Any]:
    reach.whole_school(ctx, school_id, reach.FEES)
    allocated = _allocations(ctx, school_id, body.student_ids)
    if set(body.student_ids) - allocated.keys():
        raise invalid("student_ids", "unknown")
    made = asked = 0
    for student_id in sorted(allocated):
        # From the first day the student rode; instalments before that have nothing expected.
        since = min(r.starts_on for r in allocated[student_id])
        more, back = apply(ctx, school_id, student_id, since)
        made, asked = made + more, asked + back
    reach.record(ctx, "transport_charges.made", school_id, charged=made, reversals_asked=asked)
    return {"charged": made}
