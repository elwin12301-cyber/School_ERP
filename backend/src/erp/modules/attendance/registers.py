"""Marking a section and correcting its register (Stories 1 and 4)."""

from collections import Counter
from datetime import date
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import select

from erp.core import clock, events
from erp.core.errors import AppError, conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import SectionInfo
from erp.modules.access import public as access
from erp.modules.attendance import reach, rules
from erp.modules.attendance import schemas as s
from erp.modules.attendance.models import Leave, Mark, MarkChange, Register
from erp.modules.audit.public import Event
from erp.modules.identity import public as identity
from erp.modules.students import public as students


def find(ctx: Context, section_id: UUID, on: date) -> Register | None:
    query = select(Register).where(Register.section_id == section_id, Register.on == on)
    return ctx.db.scalars(query).one_or_none()


def marks_of(ctx: Context, register: Register | None) -> dict[UUID, Mark]:
    if register is None:
        return {}
    rows = ctx.db.scalars(select(Mark).where(Mark.register_id == register.id))
    return {row.student_id: row for row in rows}


def on_leave(ctx: Context, student_ids: set[UUID], on: date) -> set[UUID]:
    query = select(Leave.student_id).where(
        Leave.student_id.in_(student_ids),
        Leave.status == "active",
        Leave.first_day <= on,
        Leave.last_day >= on,
    )
    return set(ctx.db.scalars(query))


def _allowed(ctx: Context, section: SectionInfo, on: date, kind: str) -> str:
    """What the person may do with the register now: nothing, mark or correct (R4)."""
    now = academics.today(ctx)
    active = (
        section.year.status != "closed"
        and section.active
        and section.school_id in ctx.grants.hierarchy.active_schools
        and section.campus_id in ctx.grants.hierarchy.active_campuses
    )
    if kind != "school_day" or on > now or not active:
        return "nothing"
    if not reach.may(ctx, "attendance.mark", section):
        return "nothing"
    if rules.in_time(on, now, reach.settings(ctx, section.school_id).edit_days):
        return "mark"
    return "correct" if reach.may(ctx, "attendance.correct", section) else "nothing"


def view(ctx: Context, section_id: UUID, on: date) -> Any:
    section = reach.view_section(ctx, section_id)
    return _described(ctx, section, on)


def _described(ctx: Context, section: SectionInfo, on: date) -> dict[str, Any]:
    kind, name = reach.day_kind(reach.school_days(ctx, section.year), section, on)
    stays = {x.student_id: x for x in students.stays(ctx, [section.id], on, on)}
    people = students.people_of(ctx, section, stays.values())
    register = find(ctx, section.id, on)
    marks, leave = marks_of(ctx, register), on_leave(ctx, set(stays), on)
    corrected: set[UUID] = set()
    marker = None
    if register:
        query = select(MarkChange.student_id).where(
            MarkChange.register_id == register.id, MarkChange.reason.is_not(None)
        )
        corrected = set(ctx.db.scalars(query))
        marker = identity.get_users(ctx.db, [register.marked_by])[register.marked_by].full_name
    can = _allowed(ctx, section, on, kind)
    rows = sorted(people.values(), key=lambda p: stays[p.id].roll_number or 10_000)
    return {
        "section_id": section.id,
        "on": on,
        "day": kind,
        "day_name": name,
        "marked": register is not None,
        "marked_by": marker,
        "marked_at": register.marked_at if register else None,
        "marked_later": register.marked_later if register else False,
        "students": [
            {
                "student_id": p.id,
                "full_name": p.name,
                "roll_number": stays[p.id].roll_number,
                "photo": p.photo,
                "status": marks[p.id].status if p.id in marks else None,
                "proposed": "leave" if p.id in leave else "present",
                "arrived_at": marks[p.id].arrived_at if p.id in marks else None,
                "corrected": p.id in corrected,
            }
            for p in rows
        ],
        "can": can,
        "needs_reason": can == "correct",
        "version": register.version if register else 0,
    }


def save(ctx: Context, section_id: UUID, on: date, body: s.RegisterSave) -> Any:
    """Save the whole register or nothing (FR-005)."""
    section = reach.view_section(ctx, section_id)
    access.require(
        ctx.grants, "attendance.mark", access.campus(section.school_id, section.campus_id)
    )
    section = academics.change_section(ctx, section_id, "attendance.mark")
    if not section.active:
        raise conflict("status_conflict")
    kind, _ = reach.day_kind(reach.school_days(ctx, section.year), section, on)
    if kind != "school_day":
        raise conflict("not_a_school_day")
    now = academics.today(ctx)
    if on > now:
        raise conflict("future_date")
    wanted = {m.student_id: (m.status, m.arrived_at) for m in body.marks}
    if len(wanted) != len(body.marks):
        raise invalid("marks", "listed_twice")
    if any(time and status != "late" for status, time in wanted.values()):
        raise invalid("marks", "only_for_late")

    register = find(ctx, section_id, on)
    marks = marks_of(ctx, register)
    stored = {i: (m.status, m.arrived_at) for i, m in marks.items()}
    # The answer to an earlier save may have been lost. Sending the same again is a success (R5).
    if register and all(stored.get(i) == value for i, value in wanted.items()):
        return _described(ctx, section, on)
    if (register.version if register else 0) != body.version:
        raise conflict("changed")
    stays = students.stays(ctx, [section_id], on, on)
    people = students.people_of(ctx, section, stays)
    if set(wanted) != set(people):
        raise conflict("list_changed")

    late = not rules.in_time(on, now, reach.settings(ctx, section.school_id).edit_days)
    if late:
        if not reach.may(ctx, "attendance.correct", section):
            raise AppError(403, "edit_time_over")
        if not body.reason:
            raise AppError(422, "reason_required", fields={"reason": "required"})
    first = register is None
    if register is None:
        register = Register(
            id=uuid7(),
            organization_id=ctx.organization.id,
            school_id=section.school_id,
            campus_id=section.campus_id,
            year_id=section.year.id,
            year_class_id=section.year_class_id,
            section_id=section_id,
            on=on,
            marked_by=ctx.user.id,
            marked_at=clock.now(),
            marked_later=late,
            version=1,
        )
        ctx.db.add(register)
        ctx.db.flush()
    else:
        register.version += 1
    changed = [
        (student_id, value)
        for student_id, value in wanted.items()
        if stored.get(student_id) != value
    ]
    for student_id, (status, time) in changed:
        before = marks.get(student_id)
        set_mark(ctx, register, before, student_id, status, time, body.reason if late else None,
                 keep=not first or late)  # fmt: skip
    ctx.db.flush()
    if (now - on).days <= 1:  # older marks are corrections, not news
        for student_id, (status, _) in changed:
            if status == "absent":
                events.report(
                    ctx.db,
                    "absence",
                    school_id=section.school_id,
                    student_id=student_id,
                    on=on.isoformat(),
                )
    _record(ctx, section, register, first, body.reason if late else None, [
        f"{people[i].name}: {stored[i][0] if i in stored else 'none'} → {value[0]}"
        for i, value in changed
        if not first or value[0] != "present"
    ])  # fmt: skip
    return _described(ctx, section, on)


def set_mark(
    ctx: Context,
    register: Register,
    mark: Mark | None,
    student_id: UUID,
    status: str,
    arrived_at: str | None,
    reason: str | None,
    *,
    keep: bool = True,
) -> None:
    """Change one mark. `keep` adds the earlier value to the history of the register."""
    before = mark.status if mark else None
    if mark is None:
        mark = Mark(
            organization_id=ctx.organization.id, register_id=register.id, student_id=student_id
        )
        ctx.db.add(mark)
    mark.status, mark.arrived_at = status, arrived_at
    if keep:
        ctx.db.add(
            MarkChange(
                id=uuid7(),
                organization_id=ctx.organization.id,
                register_id=register.id,
                student_id=student_id,
                before=before,
                after=status,
                reason=reason,
                changed_by=ctx.user.id,
                changed_at=clock.now(),
            )
        )


def _record(
    ctx: Context,
    section: SectionInfo,
    register: Register,
    first: bool,
    reason: str | None,
    changed: list[str],
) -> None:
    counts = Counter(m.status for m in marks_of(ctx, register).values())
    ctx.record(
        Event(
            "attendance.marked" if first else "attendance.changed",
            "success",
            "section",
            section.id,
            section.school_id,
            section.campus_id,
            new={
                "year": section.year.name,
                "class": section.class_name,
                "section": section.name,
                "on": register.on,
                "counts": ", ".join(f"{k} {v}" for k, v in sorted(counts.items())),
                "changes": changed,
                **({"reason": reason} if reason else {}),
            },
        )
    )


def history(ctx: Context, section_id: UUID, on: date) -> Any:
    section = reach.view_section(ctx, section_id)
    register = find(ctx, section_id, on)
    if register is None:
        return []
    stays = students.stays(ctx, [section_id], on, on)
    people = students.people_of(ctx, section, stays)
    query = select(MarkChange).where(MarkChange.register_id == register.id)
    rows = ctx.db.scalars(query.order_by(MarkChange.changed_at.desc(), MarkChange.id.desc()))
    shown = [r for r in rows if r.student_id in people]
    names = identity.get_users(ctx.db, {r.changed_by for r in shown})
    return [
        {
            "student_id": r.student_id,
            "full_name": people[r.student_id].name,
            "before": r.before,
            "after": r.after,
            "reason": r.reason,
            "by": names[r.changed_by].full_name,
            "at": r.changed_at,
        }
        for r in shown
    ]


def own(ctx: Context) -> Any:
    """Today's work of a class teacher."""
    now = academics.today(ctx)
    sections = academics.sections(ctx, reach.own_sections(ctx))
    mine = [x for x in sections.values() if reach.may(ctx, "attendance.view", x)]
    marked = set(
        ctx.db.scalars(
            select(Register.section_id).where(
                Register.section_id.in_([x.id for x in mine]), Register.on == now
            )
        )
    )
    return [
        {
            "section_id": x.id,
            "class_name": x.class_name,
            "section_name": x.name,
            "day": reach.day_kind(reach.school_days(ctx, x.year), x, now)[0],
            "marked": x.id in marked,
        }
        for x in sorted(mine, key=lambda x: (x.position, x.name or ""))
    ]


def require_register(ctx: Context, section_id: UUID, on: date) -> Register:
    register = find(ctx, section_id, on)
    if register is None:
        raise not_found()
    return register
