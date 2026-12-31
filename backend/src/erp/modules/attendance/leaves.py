"""Leave that a guardian asked for (Story 5, research R7).

Leave changes marks only from absent to leave, and back. Past the time limit that is a correction,
so nobody can clean up old absences by recording leave.
"""

from datetime import date
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import or_, select

from erp.core.errors import AppError, conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.access import public as access
from erp.modules.attendance import reach, registers, rules
from erp.modules.attendance import schemas as s
from erp.modules.attendance.models import Leave, Mark, Register
from erp.modules.audit.public import changes
from erp.modules.identity import public as identity
from erp.modules.students import public as students
from erp.modules.students.public import Seen

MAX_DAYS = 366
DETAILS = ("first_day", "last_day", "kind", "asked_by", "note")


def _described(ctx: Context, rows: list[Leave]) -> list[dict[str, Any]]:
    names = identity.get_users(ctx.db, {r.recorded_by for r in rows})
    return [
        {
            **{f: getattr(r, f) for f in ("id", "student_id", *DETAILS, "status", "version")},
            "recorded_by": names[r.recorded_by].full_name,
            "recorded_at": r.created_at,
        }
        for r in rows
    ]


def listing(ctx: Context, student_id: UUID) -> Any:
    seen = reach.view_student(ctx, student_id)
    query = select(Leave).where(
        Leave.student_id == student_id, Leave.school_id == seen.admission.school_id
    )
    rows = ctx.db.scalars(query.order_by(Leave.first_day.desc(), Leave.id.desc()))
    return _described(ctx, list(rows))


def _check(ctx: Context, student_id: UUID, first: date, last: date, own: UUID | None) -> None:
    if last < first:
        raise invalid("last_day", "before_first")
    if (last - first).days >= MAX_DAYS:
        raise invalid("last_day", "too_late")
    clash = select(Leave.id).where(
        Leave.student_id == student_id,
        Leave.status == "active",
        Leave.id != own,
        Leave.first_day <= last,
        Leave.last_day >= first,
    )
    if ctx.db.scalar(clash.limit(1)):
        raise conflict("leave_overlaps")


def _apply(
    ctx: Context,
    seen: Seen,
    reason: str | None,
    leave: tuple[date, date] | None,
    absent: tuple[date, date] | None = None,
) -> int:
    """Turn absences inside `leave` into leave, and leave elsewhere in `absent` into absences."""
    ranges = [r for r in (leave, absent) if r]
    rows = ctx.db.execute(
        select(Register, Mark)
        .join(Mark, Mark.register_id == Register.id)
        .where(
            Mark.student_id == seen.student.id,
            Register.school_id == seen.admission.school_id,
            Mark.status.in_(("absent", "leave")),
            or_(*(Register.on.between(*r) for r in ranges)),
        )
        .order_by(Register.on)
    ).all()
    work = []
    for register, mark in rows:
        inside = leave is not None and leave[0] <= register.on <= leave[1]
        wanted = "leave" if inside else "absent"
        if mark.status != wanted:
            work.append((register, mark, wanted))
    now, days = academics.today(ctx), reach.settings(ctx, seen.admission.school_id).edit_days
    late = [r for r, _, _ in work if not rules.in_time(r.on, now, days)]
    for year_id in {r.year_id for r, _, _ in work}:
        academics.change_year(ctx, year_id)  # refuses a closed year
    if late:
        if not ctx.grants.allows("attendance.correct", seen.scope):
            raise AppError(403, "edit_time_over")
        if not reason:
            raise AppError(422, "reason_required", fields={"reason": "required"})
    for register, mark, wanted in work:
        note = reason if register in late else None
        registers.set_mark(ctx, register, mark, seen.student.id, wanted, None, note)
        register.version += 1
    ctx.db.flush()
    return len(work)


def _values(row: Leave) -> dict[str, Any]:
    return {**{f: getattr(row, f) for f in DETAILS}, "status": row.status}


def add(ctx: Context, student_id: UUID, body: s.LeaveCreate) -> Any:
    seen = reach.view_student(ctx, student_id, change=True)
    _check(ctx, student_id, body.first_day, body.last_day, None)
    row = Leave(
        id=uuid7(),
        organization_id=ctx.organization.id,
        student_id=student_id,
        school_id=seen.admission.school_id,
        status="active",
        recorded_by=ctx.user.id,
        version=1,
        **{f: getattr(body, f) for f in DETAILS},
    )
    ctx.db.add(row)
    ctx.db.flush()
    changed = _apply(ctx, seen, body.reason, (row.first_day, row.last_day))
    extra = {"reason": body.reason} if body.reason else {}
    new = {**_values(row), "days_changed": changed, **extra}
    students.record(ctx, seen, "leave.recorded", new=new)
    ctx.db.refresh(row)
    return _described(ctx, [row])[0]


def _find(ctx: Context, leave_id: UUID, version: int) -> tuple[Seen, Leave]:
    query = select(Leave).where(Leave.id == leave_id)
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    seen = reach.view_student(ctx, row.student_id)
    if row.school_id != seen.admission.school_id:
        raise not_found()
    access.require(ctx.grants, "attendance.mark", seen.scope)
    seen = reach.view_student(ctx, row.student_id, change=True)
    row = ctx.db.scalars(query).one()
    if row.version != version:
        raise conflict("changed")
    if row.status != "active":
        raise conflict("status_conflict")
    row.version += 1
    return seen, row


def update(ctx: Context, leave_id: UUID, body: s.LeaveUpdate) -> Any:
    seen, row = _find(ctx, leave_id, body.version)
    before = _values(row)
    values = s.given(body, "note")
    first, last = values.get("first_day", row.first_day), values.get("last_day", row.last_day)
    _check(ctx, row.student_id, first, last, row.id)
    changed = _apply(ctx, seen, body.reason, (first, last), (row.first_day, row.last_day))
    for key, value in values.items():
        setattr(row, key, value)
    ctx.db.flush()
    old, new = changes(before, _values(row))
    if new:
        extra = {"reason": body.reason} if body.reason else {}
        new = {**new, "days_changed": changed, **extra}
        students.record(ctx, seen, "leave.updated", old=old, new=new)
    return _described(ctx, [row])[0]


def cancel(ctx: Context, leave_id: UUID, body: s.LeaveCancel) -> Any:
    seen, row = _find(ctx, leave_id, body.version)
    changed = _apply(ctx, seen, body.reason, None, (row.first_day, row.last_day))
    row.status = "cancelled"
    ctx.db.flush()
    extra = {"reason": body.reason} if body.reason else {}
    new = {"status": "cancelled", "days_changed": changed, **extra}
    students.record(ctx, seen, "leave.cancelled", old=_values(row) | {"status": "active"}, new=new)
    return _described(ctx, [row])[0]
