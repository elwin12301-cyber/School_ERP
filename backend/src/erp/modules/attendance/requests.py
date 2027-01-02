"""Leave that a guardian asks for in the portal (feature 007, FR-013, research R15).

A request changes nothing. When staff accept it, leave is recorded by the same code, with the same
rules, as when a guardian asks on paper.
"""

from datetime import date, timedelta
from typing import Any, cast
from uuid import UUID, uuid7

from sqlalchemy import func, select

from erp.core import clock, events, idempotency, paging
from erp.core.errors import AppError, conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.access import public as access
from erp.modules.attendance import leaves, reach
from erp.modules.attendance import schemas as s
from erp.modules.attendance.models import Leave, LeaveRequest
from erp.modules.identity import public as identity
from erp.modules.students import public as students
from erp.modules.students.public import Child, Seen

EARLIEST = timedelta(days=7)
FURTHEST = timedelta(days=366)


def _values(row: LeaveRequest) -> dict[str, Any]:
    names = ("first_day", "last_day", "kind", "note", "status", "answer")
    return {n: getattr(row, n) for n in names if getattr(row, n) is not None}


# For families


def _for_family(ctx: Context, row: LeaveRequest) -> dict[str, Any]:
    mine = row.asked_by == ctx.user.id
    return {
        "id": row.id,
        "first_day": row.first_day,
        "last_day": row.last_day,
        "kind": row.kind,
        "note": row.note if mine else None,  # parents may live apart
        "status": row.status,
        "answer": row.answer if mine else None,
        "asked_by_me": mine,
        "asked_at": row.created_at,
    }


def _own(child: Child) -> Any:
    row = LeaveRequest
    return select(row).where(row.student_id == child.student_id, row.school_id == child.school_id)


def of_child(ctx: Context, child: Child) -> list[dict[str, Any]]:
    rows = ctx.db.scalars(_own(child).order_by(LeaveRequest.id.desc()).limit(100))
    return [_for_family(ctx, r) for r in rows]


def waiting(ctx: Context, child: Child) -> int:
    query = _own(child).where(LeaveRequest.status == "waiting").subquery()
    return ctx.db.scalar(select(func.count()).select_from(query)) or 0


def _change(ctx: Context, child: Child) -> None:
    if child.school_id not in ctx.grants.hierarchy.active_schools:
        raise conflict("school_suspended")
    students.lock(ctx, [child.student_id])


def ask(
    ctx: Context, child: Child, key: str, first: date, last: date, kind: str, note: str | None
) -> dict[str, Any]:
    _change(ctx, child)
    asked = {"student": child.student_id, "first": first, "last": last, "kind": kind, "note": note}
    if earlier := idempotency.previous(ctx.db, "askChildLeave", key, asked):
        return _for_family(ctx, ctx.db.get_one(LeaveRequest, earlier))
    now = academics.today(ctx)
    if last < first:
        raise invalid("last_day", "before_first")
    if first < now - EARLIEST:
        raise invalid("first_day", "too_early")
    if last > now + FURTHEST or (last - first) >= FURTHEST:
        raise invalid("last_day", "too_late")
    if child.last_day is not None and last > child.last_day:
        raise conflict("not_present")
    row = LeaveRequest
    for table, status in ((row, "waiting"), (Leave, "active")):
        clash = select(table.id).where(
            table.student_id == child.student_id,
            table.status == status,
            table.first_day <= last,
            table.last_day >= first,
        )
        if ctx.db.scalar(clash.limit(1)):
            raise conflict("leave_overlaps")
    new = LeaveRequest(
        id=uuid7(),
        organization_id=ctx.organization.id,
        student_id=child.student_id,
        school_id=child.school_id,
        campus_id=child.campus_id,
        first_day=first,
        last_day=last,
        kind=kind,
        note=note,
        asked_by=ctx.user.id,
        status="waiting",
        version=1,
    )
    ctx.db.add(new)
    ctx.db.flush()
    ctx.db.refresh(new)
    idempotency.remember(ctx.db, "askChildLeave", key, asked, new.id)
    students.record(ctx, child.seen, "leave_request.created", new=_values(new))
    return _for_family(ctx, new)


def withdraw(ctx: Context, child: Child, leave_request_id: UUID) -> dict[str, Any]:
    _change(ctx, child)
    query = _own(child).where(LeaveRequest.id == leave_request_id)
    row = ctx.db.scalars(query).one_or_none()
    if row is None or row.asked_by != ctx.user.id:
        raise not_found()
    if row.status != "waiting":
        raise conflict("already_decided")
    row.status = "withdrawn"
    row.version += 1
    ctx.db.flush()
    students.record(ctx, child.seen, "leave_request.withdrawn", new=_values(row))
    return _for_family(ctx, row)


# For staff


def _described(ctx: Context, rows: list[LeaveRequest]) -> list[dict[str, Any]]:
    seen = students.many(ctx, {r.student_id for r in rows})
    places = students.place_of(ctx, list(seen.values()))
    people = identity.get_users(
        ctx.db, {r.asked_by for r in rows} | {r.decided_by for r in rows if r.decided_by}
    )
    result = []
    for r in rows:
        child, place = seen.get(r.student_id), places.get(r.student_id)
        if child is None or child.admission.school_id != r.school_id:
            continue
        may = r.status == "waiting" and ctx.grants.allows("attendance.mark", child.scope)
        result.append(
            {
                "id": r.id,
                "student_id": r.student_id,
                "full_name": child.name,
                "class_name": place.class_name if place else "",
                "section_name": place.name if place else None,
                "first_day": r.first_day,
                "last_day": r.last_day,
                "kind": r.kind,
                "note": r.note,
                "asked_by": people[r.asked_by].full_name,
                "asked_at": r.created_at,
                "status": r.status,
                "decided_by": people[r.decided_by].full_name if r.decided_by else None,
                "answer": r.answer,
                "may_decide": may,
                "version": r.version,
            }
        )
    return result


def listing(ctx: Context, campus_id: UUID, status: str | None, cursor: str | None) -> Any:
    """Requests of the campus, or for class teachers those of the own sections."""
    school_id = ctx.grants.hierarchy.campus_schools.get(campus_id)
    if school_id is None:
        raise not_found()
    scope = access.campus(school_id, campus_id)
    if not ctx.grants.allows("attendance.mark", scope):
        raise not_found()
    row = LeaveRequest
    query = select(row).where(row.campus_id == campus_id)
    if not ctx.grants.allows("attendance.view_all", scope):
        now = academics.today(ctx)
        mine = students.stays(ctx, reach.own_sections(ctx), now, now)
        query = query.where(row.student_id.in_({x.student_id for x in mine}))
    if status:
        query = query.where(row.status == status)
    rows, following = paging.page(ctx.db, query, row.id, cursor, 50)
    return {"items": _described(ctx, rows), "next_cursor": following}


def _find(ctx: Context, leave_request_id: UUID) -> tuple[Seen, LeaveRequest]:
    query = select(LeaveRequest).where(LeaveRequest.id == leave_request_id)
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    seen = reach.view_student(ctx, row.student_id)
    if seen.admission.school_id != row.school_id:
        raise not_found()
    access.require(ctx.grants, "attendance.mark", seen.scope)
    seen = reach.view_student(ctx, row.student_id, change=True)
    return seen, ctx.db.scalars(query).one()


def decide(ctx: Context, leave_request_id: UUID, body: s.LeaveDecision) -> Any:
    seen, row = _find(ctx, leave_request_id)
    if row.status != "waiting":
        raise conflict("already_decided")
    if row.version != body.version:
        raise conflict("changed")
    if not body.accept and not body.answer:
        raise AppError(422, "reason_required", fields={"answer": "required"})
    if body.accept:
        by = identity.get_users(ctx.db, [row.asked_by])[row.asked_by].full_name
        leave = leaves.add(
            ctx,
            row.student_id,
            s.LeaveCreate(
                first_day=row.first_day,
                last_day=row.last_day,
                kind=cast(Any, row.kind),  # the same kinds, checked when asked
                asked_by=by,
                note=row.note if row.note and len(row.note) > 2 else None,
                reason=body.reason,
            ),
        )
        row.leave_id = leave["id"]
    row.status = "accepted" if body.accept else "refused"
    row.decided_by, row.decided_at, row.answer = ctx.user.id, clock.now(), body.answer
    row.version += 1
    ctx.db.flush()
    students.record(ctx, seen, f"leave_request.{row.status}", new=_values(row))
    events.report(ctx.db, "leave", leave_request_id=row.id)
    return _described(ctx, [row])[0]
