"""A person's last working day, the end of their access, and their letters (Story 5)."""

import logging
from datetime import date, datetime, time, timedelta
from typing import Any
from uuid import UUID, uuid7
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from erp.adapters import pdf
from erp.core import clock, jobs
from erp.core.errors import AppError, conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.access import public as access
from erp.modules.audit import public as audit
from erp.modules.hr import leave, pay_setup, reach, records
from erp.modules.hr import schemas as s
from erp.modules.hr.models import Letter, Staff
from erp.modules.hr.settings import check_version
from erp.modules.identity import public as identity
from erp.modules.organizations import public as organizations

KIND = "staff_leaving"
log = logging.getLogger("erp.hr")


def view(ctx: Context, staff_id: UUID) -> s.Leaving:
    staff = reach.person(ctx, staff_id, "hr.manage")
    classes: list[str] = []
    if staff.user_id:
        taught = academics.classes_taught(ctx, [staff.user_id], records.today(ctx))
        classes = taught.get(staff.user_id, [])
    owed = None
    campus = access.campus(staff.school_id, staff.campus_id)
    if any(ctx.grants.allows(code, campus) for code in ("payroll.prepare", "payroll.approve")):
        taken = pay_setup.recovered(ctx, staff_id)
        owed = sum(
            row.amount - taken.get(str(row.id), 0)
            for row in pay_setup.advances_of(ctx, staff_id)
            if not row.closed
        )
    return s.Leaving(
        classes=classes,
        leave_remaining=sum(b.remaining for b in leave.balances(ctx, staff).items),
        advance_owed=owed,
        hand_back=staff.hand_back,
    )


def save(ctx: Context, staff_id: UUID, body: s.LeavingSave) -> object:
    """Set, change or take back a last working day."""
    staff = reach.person(ctx, staff_id, "hr.manage")
    reach.lock(ctx, staff.school_id)
    staff = reach.person(ctx, staff_id, "hr.manage")
    reach.change_campus(ctx, staff.school_id, staff.campus_id, "hr.manage")
    check_version(staff, body.version)
    pay_setup.not_own(ctx, staff)
    if body.left_on is not None:
        if body.left_on < staff.joined_on:
            raise invalid("left_on", "invalid")
        if staff.user_id:
            # Nobody ends the account of someone whose roles reach further than their own.
            access.require_authority(ctx.db, ctx.grants, "hr.manage", ctx.user.id, staff.user_id)
            access.ensure_administrator_remains(ctx.db, without=staff.user_id)
    staff.left_on = body.left_on
    staff.leaving_reason = body.reason if body.left_on else None
    staff.hand_back = body.hand_back
    ctx.db.flush()
    records.record(
        ctx, staff, "hr_leaving.set",
        left_on=body.left_on.isoformat() if body.left_on else None, reason=staff.leaving_reason,
    )  # fmt: skip
    if body.left_on is not None and staff.user_id:
        _queue(ctx.db, staff.id, body.left_on, ctx.organization.time_zone)
    return staff


def _queue(db: Session, staff_id: UUID, left_on: date, zone: str) -> None:
    """At the start of the day after. A day already over means at once."""
    after = datetime.combine(left_on + timedelta(days=1), time(), ZoneInfo(zone))
    jobs.enqueue(
        db,
        KIND,
        {"staff_id": str(staff_id)},
        after=after if after > clock.now() else None,
    )


@jobs.handler(KIND)
def end_access(db: Session, payload: dict[str, Any]) -> None:
    staff = db.get(Staff, UUID(payload["staff_id"]), with_for_update=True)
    if staff is None or staff.user_id is None or staff.left_on is None:
        return
    today = clock.now().astimezone(ZoneInfo(organizations.current(db).time_zone)).date()
    if staff.left_on >= today:
        return  # the day was moved; the change queued its own job
    try:
        access.ensure_administrator_remains(db, without=staff.user_id)
    except AppError:
        log.warning("account of the last administrator kept")
        return
    events = [
        access.assignment_event("assignment.removed", assigned, staff.full_name)
        for assigned in access.remove_all(db, staff.user_id)
    ]
    academics.end_teaching(db, staff.user_id, staff.left_on)
    if identity.end_account(db, staff.user_id):
        events.append(
            audit.Event(
                "user.deactivated", "success", "user", staff.user_id, staff.school_id,
                new={"status": "inactive"},
            )
        )  # fmt: skip
    events.append(
        audit.Event(
            "hr_leaving.ended", "success", "staff", staff.id, staff.school_id,
            new={"number": staff.employee_number},
        )
    )  # fmt: skip
    audit.record_all(db, audit.SYSTEM, events)


# Letters


def _content(ctx: Context, staff: Staff) -> dict[str, Any]:
    return {
        "school": ctx.grants.hierarchy.school_names[staff.school_id],
        "name": staff.full_name,
        "employee_number": staff.employee_number,
        "designation": staff.designation,
        "department": staff.department,
        "joined_on": staff.joined_on.isoformat(),
        "left_on": staff.left_on.isoformat() if staff.left_on else "",
    }


def letters(ctx: Context, staff_id: UUID) -> s.Letters:
    reach.person(ctx, staff_id, "hr.manage")
    query = select(Letter).where(Letter.staff_id == staff_id).order_by(Letter.at, Letter.id)
    return s.Letters(items=[s.Letter.model_validate(r) for r in ctx.db.scalars(query)])


def make(ctx: Context, staff_id: UUID, body: s.LetterMake) -> object:
    staff = reach.person(ctx, staff_id, "hr.manage")
    reach.lock(ctx, staff.school_id)
    staff = reach.person(ctx, staff_id, "hr.manage")
    reach.change_campus(ctx, staff.school_id, staff.campus_id, "hr.manage")
    pay_setup.not_own(ctx, staff)
    if staff.left_on is None or staff.left_on >= records.today(ctx):
        raise conflict("not_left")
    count = ctx.db.scalars(
        select(func.count()).select_from(Letter).where(Letter.school_id == staff.school_id)
    ).one()
    prefix = reach.settings(ctx, staff.school_id).number_prefix
    row = Letter(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=staff.school_id,
        staff_id=staff.id,
        kind=body.kind,
        number=f"{prefix}-L{count + 1:04d}",
        content=_content(ctx, staff),
        by=ctx.user.id,
    )
    ctx.db.add(row)
    ctx.db.flush()
    records.record(ctx, staff, "hr_letter.made", kind=row.kind, number=row.number)
    return row


def _day(text: str) -> str:
    return f"{date.fromisoformat(text):%d %B %Y}"


def download(ctx: Context, letter_id: UUID) -> tuple[bytes, str]:
    row = ctx.db.get(Letter, letter_id)
    if row is None:
        raise not_found()
    staff = reach.person(ctx, row.staff_id, "hr.manage")
    c = {k: pdf.text(v) if v else "" for k, v in row.content.items()}
    joined, left = _day(row.content["joined_on"]), _day(row.content["left_on"])
    if row.kind == "experience":
        title = "Experience letter"
        department = f" in the {c['department']} department" if c["department"] else ""
        words = (
            f"This is to certify that {c['name']}, employee number {c['employee_number']}, "
            f"worked at {c['school']} as {c['designation']}{department} "
            f"from {joined} to {left}."
        )
    else:
        title = "Relieving letter"
        words = (
            f"{c['name']}, employee number {c['employee_number']}, {c['designation']}, "
            f"is relieved from the service of {c['school']} after the close of work on {left}."
        )
    body = (
        f"<div class='head'><h1>{c['school']}</h1><p>{title}</p></div>"
        f"<p>Number {pdf.text(row.number)}. Issued on {row.at:%d %B %Y}.</p>"
        f"<p>{words}</p><p style='margin-top:4em'>Signature and seal</p>"
    )
    data = pdf.make(title, body)
    records.record(ctx, staff, "hr_letter.downloaded", kind=row.kind, number=row.number)
    return data, f"{row.kind}-{row.number}.pdf"
