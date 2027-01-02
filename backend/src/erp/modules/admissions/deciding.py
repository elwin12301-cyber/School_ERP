"""Offers, the waiting list, answers and draws (Story 4).

Only a person decides. A draw orders names at random and changes no application by itself.
"""

import random
from collections import Counter
from collections.abc import Sequence
from datetime import date
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import func, select

from erp.core import clock, events
from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.admissions import applications, forms, reach
from erp.modules.admissions import schemas as s
from erp.modules.admissions.models import (
    AdmissionRound,
    Application,
    Decision,
    Draw,
    RoundClass,
)
from erp.modules.audit.public import Event
from erp.modules.identity import public as identity

# An admitted, accepted or withdrawn application is past deciding.
OPEN_TO_DECISION = ("received", "waiting_list", "offered", "not_selected")


def _class(
    ctx: Context, round_class_id: UUID, code: str, *, change: bool = False
) -> tuple[RoundClass, AdmissionRound]:
    """A class of a round that the person may see, or change."""
    row = ctx.db.execute(
        select(RoundClass, AdmissionRound)
        .join(AdmissionRound, AdmissionRound.id == RoundClass.round_id)
        .where(RoundClass.id == round_class_id)
    ).one_or_none()
    if row is None or not reach.sees_campus(
        ctx, "admission.view", row[1].school_id, row[1].campus_id
    ):
        raise not_found()
    reach.view(ctx, row[1].school_id)
    if change:
        reach.change_campus(ctx, row[1].school_id, row[1].campus_id, code)
    return row[0], row[1]


def _holds_seat(row: Application, today: date) -> bool:
    """An offer after its last day holds nothing. This is worked out when read (research R6)."""
    if row.status in ("accepted", "admitted"):
        return True
    return row.status == "offered" and (row.offer_last_day or today) >= today


def _in_class(ctx: Context, round_class_id: UUID) -> Sequence[Application]:
    query = select(Application).where(Application.round_class_id == round_class_id)
    return ctx.db.scalars(query.order_by(Application.id)).all()


def _note(
    ctx: Context,
    row: Application,
    kind: str,
    by: UUID | None,
    *,
    reason: str | None = None,
    last_day: date | None = None,
    over_seats_reason: str | None = None,
) -> None:
    """One more line of the application's history. Earlier lines stay as they are."""
    ctx.db.add(
        Decision(
            id=uuid7(),
            organization_id=ctx.organization.id,
            application_id=row.id,
            kind=kind,
            reason=reason,
            last_day=last_day,
            position=row.waiting_position if kind == "waiting" else None,
            over_seats_reason=over_seats_reason,
            by=by,
        )
    )


def _last_place(ctx: Context, round_class_id: UUID) -> int:
    query = select(func.max(Application.waiting_position)).where(
        Application.round_class_id == round_class_id, Application.status == "waiting_list"
    )
    return ctx.db.scalar(query) or 0


def decide(ctx: Context, school_id: UUID, body: s.Decide) -> list[dict[str, Any]]:
    reach.view(ctx, school_id)
    reach.lock(ctx, school_id)  # so that two offers cannot take the last seat
    query = select(Application).where(
        Application.school_id == school_id, Application.id.in_(body.application_ids)
    )
    found = {row.id: row for row in ctx.db.scalars(query.with_for_update())}
    if len(found) != len(set(body.application_ids)):
        raise not_found()
    rows = [found[id_] for id_ in dict.fromkeys(body.application_ids)]
    for row in rows:
        reach.change_campus(ctx, school_id, row.campus_id, "admission.decide")
        if row.status not in OPEN_TO_DECISION or row.scrubbed_at:
            raise conflict("already_admitted" if row.status == "admitted" else "status_conflict")
    today = forms.today(ctx)
    last_day = None
    over: set[UUID] = set()
    if body.kind == "offer":
        last_day = body.last_day
        if last_day is None:
            raise invalid("last_day", "required")
        if last_day < today:
            raise invalid("last_day", "past_date")
        wanted = Counter(row.round_class_id for row in rows)
        for round_class_id, number in wanted.items():
            seats = ctx.db.get_one(RoundClass, round_class_id).seats
            taken = sum(
                _holds_seat(other, today) and other.id not in found
                for other in _in_class(ctx, round_class_id)
            )
            if taken + number > seats:
                if not body.over_seats_reason:
                    raise conflict("seats_full")
                over.add(round_class_id)
    status = {"offer": "offered", "waiting": "waiting_list", "not_selected": "not_selected"}
    for row in rows:
        if body.kind == "waiting":
            if row.status != "waiting_list":
                row.waiting_position = _last_place(ctx, row.round_class_id) + 1
        else:
            row.waiting_position = None
        row.status, row.offer_last_day = status[body.kind], last_day
        row.closed_at = clock.now() if body.kind == "not_selected" else None
        row.version += 1
        _note(
            ctx,
            row,
            body.kind,
            ctx.user.id,
            reason=body.reason,
            last_day=last_day,
            over_seats_reason=body.over_seats_reason if row.round_class_id in over else None,
        )
        ctx.db.flush()
        applications.record(
            ctx,
            "application.decided",
            row,
            status=row.status,
            reason=body.reason,
            last_day=str(last_day) if last_day else None,
        )
        events.report(ctx.db, "admission", application_id=row.id)
    return [applications.out(ctx, row) for row in rows]


def answer(ctx: Context, row: Application, accept: bool, by: UUID | None) -> None:
    """Accept or decline an offer, by the family or for it at the office. `row` is locked."""
    if row.status != "offered":
        raise conflict("status_conflict")
    if row.offer_last_day is not None and row.offer_last_day < forms.today(ctx):
        raise conflict("offer_expired")
    row.status = "accepted" if accept else "not_selected"
    row.closed_at = None if accept else clock.now()
    row.version += 1
    _note(ctx, row, "accepted" if accept else "declined", by, last_day=row.offer_last_day)
    ctx.db.flush()
    applications.record(ctx, "application.answered", row, status=row.status)


def record_answer(ctx: Context, application_id: UUID, body: s.OfferAnswer) -> dict[str, Any]:
    row = applications.change(ctx, application_id)
    answer(ctx, row, body.accept, ctx.user.id)
    return applications.out(ctx, row)


def _waiting(ctx: Context, round_class_id: UUID) -> list[Application]:
    waiting = [r for r in _in_class(ctx, round_class_id) if r.status == "waiting_list"]
    return sorted(waiting, key=lambda r: (r.waiting_position or 0, r.id))


def waiting_list(ctx: Context, round_class_id: UUID) -> list[dict[str, Any]]:
    _, round_ = _class(ctx, round_class_id, "admission.view")
    return applications.lines(ctx, round_.school_id, _waiting(ctx, round_class_id))


def order_waiting_list(
    ctx: Context, round_class_id: UUID, body: s.WaitingOrder
) -> list[dict[str, Any]]:
    _, round_ = _class(ctx, round_class_id, "admission.decide", change=True)
    reach.lock(ctx, round_.school_id)
    now = {row.id: row for row in _waiting(ctx, round_class_id)}
    # The whole list, so that an order made from an old page is not accepted.
    if sorted(body.application_ids) != sorted(now):
        raise conflict("changed")
    for position, application_id in enumerate(body.application_ids, start=1):
        row = now[application_id]
        if row.waiting_position == position:
            continue
        row.waiting_position = position
        row.version += 1
        _note(ctx, row, "waiting", ctx.user.id, reason=body.reason)
        ctx.db.flush()
        applications.record(ctx, "application.decided", row, position=position, reason=body.reason)
    return waiting_list(ctx, round_class_id)


def _draws(ctx: Context, round_class_id: UUID) -> list[dict[str, Any]]:
    query = select(Draw).where(Draw.round_class_id == round_class_id).order_by(Draw.id)
    found = ctx.db.scalars(query).all()
    people = identity.get_users(ctx.db, {d.by for d in found})
    return [
        {
            "id": d.id,
            "participants": d.participants,
            "reason": d.reason,
            "by": people[d.by].full_name,
            "at": d.at,
        }
        for d in found
    ]


def draws(ctx: Context, round_class_id: UUID) -> list[dict[str, Any]]:
    _class(ctx, round_class_id, "admission.view")
    return _draws(ctx, round_class_id)


def hold_draw(ctx: Context, round_class_id: UUID, body: s.DrawRun) -> dict[str, Any]:
    """Everyone not yet decided, in an order from the system's secure random source (R7).

    Children allotted by the state have their places already and do not take part.
    """
    _, round_ = _class(ctx, round_class_id, "admission.decide", change=True)
    reach.lock(ctx, round_.school_id)
    earlier = _draws(ctx, round_class_id)
    if earlier and not body.reason:
        raise invalid("reason", "required")
    numbers = [
        row.number
        for row in _in_class(ctx, round_class_id)
        if row.status == "received" and row.source != "state" and not row.scrubbed_at
    ]
    if not numbers:
        raise conflict("status_conflict")
    random.SystemRandom().shuffle(numbers)
    row = Draw(
        id=uuid7(),
        organization_id=ctx.organization.id,
        round_class_id=round_class_id,
        participants=numbers,
        reason=body.reason,
        by=ctx.user.id,
    )
    ctx.db.add(row)
    ctx.db.flush()
    ctx.record(
        Event(
            "admission_draw.held",
            "success",
            "admission_draw",
            row.id,
            round_.school_id,
            round_.campus_id,
            new={"class": str(round_class_id), "students": len(numbers), "reason": body.reason},
        )
    )
    return _draws(ctx, round_class_id)[-1]


def seats(ctx: Context, round_id: UUID) -> list[dict[str, Any]]:
    round_ = ctx.db.get(AdmissionRound, round_id)
    if round_ is None or not reach.sees_campus(
        ctx, "admission.view", round_.school_id, round_.campus_id
    ):
        raise not_found()
    reach.view(ctx, round_.school_id)
    names = academics.class_names(ctx, round_.school_id)
    order = {id_: place for place, id_ in enumerate(names)}
    query = select(RoundClass).where(RoundClass.round_id == round_id)
    today = forms.today(ctx)
    result = []
    for item in sorted(ctx.db.scalars(query), key=lambda c: order.get(c.class_id, 0)):
        rows = _in_class(ctx, item.id)
        counts = Counter(r.status for r in rows if r.status != "offered" or _holds_seat(r, today))
        taken = counts["offered"] + counts["accepted"] + counts["admitted"]
        result.append(
            {
                "round_class_id": item.id,
                "class_name": names.get(item.class_id, ""),
                "seats": item.seats,
                "applications": len(rows),
                **{k: counts[k] for k in ("offered", "accepted", "admitted")},
                "waiting": counts["waiting_list"],
                "free": max(item.seats - taken, 0),
            }
        )
    return result
