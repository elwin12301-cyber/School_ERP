"""Conversations between a guardian and a teacher about one child (story 4, research R10).

A teacher reads and writes only while they teach the child. Leaders see who talks with whom, and
read only after giving a reason, which is kept.
"""

from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, select

from erp.adapters import email
from erp.core import clock, jobs, paging
from erp.core.errors import invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.access import public as access
from erp.modules.audit.public import Event
from erp.modules.communication import reach
from erp.modules.communication.models import Thread, ThreadMessage, ThreadOpening
from erp.modules.identity import public as identity
from erp.modules.organizations import public as organizations
from erp.modules.portal import public as portal
from erp.modules.students import public as students
from erp.modules.students.public import Child

MAIL_APART = timedelta(hours=1)


def _names(ctx: Context, user_ids: set[UUID]) -> dict[UUID, str]:
    return {i: u.full_name for i, u in identity.get_users(ctx.db, user_ids).items()}


def _child_names(ctx: Context, rows: list[Thread]) -> dict[UUID, str]:
    found: dict[UUID, str] = {}
    for school in {r.school_id for r in rows}:
        ids = {r.student_id for r in rows if r.school_id == school}
        found |= {i: x.name for i, x in students.at_school(ctx, ids, school).items()}
    return found


def _views(ctx: Context, rows: list[Thread], *, family: bool) -> list[dict[str, Any]]:
    children = _child_names(ctx, rows)
    names = _names(ctx, {r.teacher_id if family else r.guardian_user_id for r in rows})
    query = (
        select(ThreadMessage.thread_id, func.count())
        .where(
            ThreadMessage.thread_id.in_([r.id for r in rows]),
            ThreadMessage.by != ctx.user.id,
            ThreadMessage.seen_at.is_(None),
        )
        .group_by(ThreadMessage.thread_id)
    )
    unread = dict(ctx.db.execute(query).tuples().all())
    return [
        {
            "id": r.id,
            "student_name": children.get(r.student_id, ""),
            "with_name": names.get(r.teacher_id if family else r.guardian_user_id, ""),
            "last_at": r.last_at,
            "unread": unread.get(r.id, 0),
        }
        for r in rows
    ]


def _messages(ctx: Context, row: Thread) -> list[ThreadMessage]:
    query = select(ThreadMessage).where(ThreadMessage.thread_id == row.id)
    return list(ctx.db.scalars(query.order_by(ThreadMessage.id)))


def _conversation(
    ctx: Context, row: Thread, *, family: bool, may_write: bool, read: bool = True
) -> dict[str, Any]:
    found = _messages(ctx, row)
    if read:
        # Only the fact of being seen may be set on a message.
        for item in found:
            if item.by != ctx.user.id and item.seen_at is None:
                item.seen_at = clock.now()
        ctx.db.flush()
    names = _names(ctx, {m.by for m in found})
    return {
        "thread": _views(ctx, [row], family=family)[0],
        "messages": [
            {
                "id": m.id,
                "mine": m.by == ctx.user.id,
                "from_name": names.get(m.by, ""),
                "body": m.body,
                "at": m.at,
                "seen": m.seen_at is not None,
            }
            for m in found
        ],
        "may_write": may_write,
    }


def _add(ctx: Context, row: Thread, body: str, to: UUID) -> None:
    ctx.db.add(
        ThreadMessage(
            organization_id=ctx.organization.id,
            thread_id=row.id,
            by=ctx.user.id,
            body=body,
            at=clock.now(),
        )
    )
    row.last_at = clock.now()
    # At most one email an hour for a conversation, and never its words.
    if row.mailed_at is None or row.mailed_at < clock.now() - MAIL_APART:
        row.mailed_at = clock.now()
        payload = {"user_id": str(to), "school_id": str(row.school_id)}
        jobs.enqueue(ctx.db, "comm_thread_mail", payload)
    ctx.db.flush()


@jobs.handler("comm_thread_mail")
def mail(db: Any, payload: dict[str, Any]) -> None:
    user = identity.get_users(db, [UUID(payload["user_id"])]).get(UUID(payload["user_id"]))
    if user is None or user.status != "active" or not (user.email and user.email_verified):
        return
    organization = organizations.current(db)
    school = organizations.hierarchy(db).school_names.get(UUID(payload["school_id"]), "")
    email.send(
        user.email,
        "school_news",
        user.language or organization.default_language,
        organization.slug,
        school=school or organization.name,
    )


# The family side. Only children the portal gives.


def _child(ctx: Context, student_id: UUID) -> Child:
    found = next((c for c in portal.children(ctx) if c.student_id == student_id), None)
    if found is None:
        raise not_found()
    reach.enabled(ctx, found.school_id)
    return found


def _teaching(
    ctx: Context, school_id: UUID, student_id: UUID
) -> tuple[dict[UUID, list[str]], UUID]:
    """Who teaches the child today and what, and the campus of the child."""
    today = academics.today(ctx)
    found = students.family_contacts(ctx, school_id, today, student_ids=[student_id])
    if not found:
        return {}, school_id
    section_id, campus_id = found[0].section_id, found[0].campus_id
    section = academics.sections(ctx, [section_id])[section_id]
    return academics.teachers_of(ctx, section, today), campus_id


def teachers(ctx: Context, student_id: UUID) -> dict[str, Any]:
    child = _child(ctx, student_id)
    found, _ = _teaching(ctx, child.school_id, student_id)
    names = _names(ctx, set(found))
    items = [
        {"user_id": u, "name": names[u], "teaches": ", ".join(what)}
        for u, what in found.items()
        if u in names
    ]
    return {"items": sorted(items, key=lambda i: i["name"])}


def child_threads(ctx: Context, student_id: UUID) -> dict[str, Any]:
    child = _child(ctx, student_id)
    query = (
        select(Thread)
        .where(Thread.student_id == student_id, Thread.guardian_id == child.guardian_id)
        .order_by(Thread.last_at.desc())
    )
    return {"items": _views(ctx, list(ctx.db.scalars(query)), family=True)}


def _find(ctx: Context, student_id: UUID, guardian_id: UUID, teacher_id: UUID) -> Thread | None:
    query = select(Thread).where(
        Thread.student_id == student_id,
        Thread.guardian_id == guardian_id,
        Thread.teacher_id == teacher_id,
    )
    return ctx.db.scalars(query.with_for_update()).one_or_none()


def start_family(ctx: Context, student_id: UUID, teacher_id: UUID, body: str) -> dict[str, Any]:
    child = _child(ctx, student_id)
    found, campus_id = _teaching(ctx, child.school_id, student_id)
    if teacher_id not in found:
        raise invalid("teacher_id", "unknown")
    row = _find(ctx, student_id, child.guardian_id, teacher_id)
    if row is None:
        row = Thread(
            organization_id=ctx.organization.id,
            school_id=child.school_id,
            campus_id=campus_id,
            student_id=student_id,
            guardian_id=child.guardian_id,
            guardian_user_id=ctx.user.id,
            teacher_id=teacher_id,
        )
        ctx.db.add(row)
        ctx.db.flush()
    row.guardian_user_id = ctx.user.id
    _add(ctx, row, body, teacher_id)
    return _conversation(ctx, row, family=True, may_write=True)


def _family_thread(ctx: Context, thread_id: UUID) -> tuple[Thread, bool]:
    row = ctx.db.get(Thread, thread_id, with_for_update=True)
    if row is None:
        raise not_found()
    child = _child(ctx, row.student_id)
    if child.guardian_id != row.guardian_id:
        raise not_found()
    teaching, _ = _teaching(ctx, row.school_id, row.student_id)
    return row, row.teacher_id in teaching


def family_thread(ctx: Context, thread_id: UUID) -> dict[str, Any]:
    row, may = _family_thread(ctx, thread_id)
    return _conversation(ctx, row, family=True, may_write=may)


def reply_family(ctx: Context, thread_id: UUID, body: str) -> dict[str, Any]:
    row, may = _family_thread(ctx, thread_id)
    if not may:
        raise not_found()
    row.guardian_user_id = ctx.user.id
    _add(ctx, row, body, row.teacher_id)
    return _conversation(ctx, row, family=True, may_write=True)


# The teacher side.


def _contacts(ctx: Context) -> list[tuple[UUID, students.FamilyContact, UUID]]:
    """Guardians with portal access to students the person teaches, with their school."""
    sections = academics.sections(ctx, reach.own_sections(ctx))
    result = []
    for school_id in {s.school_id for s in sections.values()}:
        if not reach.settings(ctx, school_id).enabled:
            continue
        here = [
            i
            for i, s in sections.items()
            if s.school_id == school_id
            and ctx.grants.allows("message.converse", access.campus(school_id, s.campus_id))
        ]
        found = students.family_contacts(ctx, school_id, academics.today(ctx), section_ids=here)
        accounts = portal.accounts(ctx, {c.guardian_id for c in found})
        result += [
            (school_id, c, accounts[(c.guardian_id, c.student_id)].user_id)
            for c in found
            if (c.guardian_id, c.student_id) in accounts
        ]
    return result


def contacts(ctx: Context) -> dict[str, Any]:
    items = [
        {
            "guardian_id": c.guardian_id,
            "student_id": c.student_id,
            "guardian_name": c.name,
            "student_name": c.student_name,
            "relationship": c.relationship,
        }
        for _, c, _ in _contacts(ctx)
    ]
    return {"items": sorted(items, key=lambda i: (i["student_name"], i["guardian_name"]))}


def _taught(ctx: Context) -> set[tuple[UUID, UUID]]:
    return {(c.guardian_id, c.student_id) for _, c, _ in _contacts(ctx)}


def my_threads(ctx: Context) -> dict[str, Any]:
    taught = _taught(ctx)
    query = select(Thread).where(Thread.teacher_id == ctx.user.id).order_by(Thread.last_at.desc())
    rows = [r for r in ctx.db.scalars(query) if (r.guardian_id, r.student_id) in taught]
    return {"items": _views(ctx, rows, family=False)}


def start_teacher(ctx: Context, guardian_id: UUID, student_id: UUID, body: str) -> dict[str, Any]:
    found = next(
        (
            (school, c, user)
            for school, c, user in _contacts(ctx)
            if (c.guardian_id, c.student_id) == (guardian_id, student_id)
        ),
        None,
    )
    if found is None:
        raise not_found()
    school_id, contact, user_id = found
    reach.require_active_school(ctx, school_id)
    row = _find(ctx, student_id, guardian_id, ctx.user.id)
    if row is None:
        row = Thread(
            organization_id=ctx.organization.id,
            school_id=school_id,
            campus_id=contact.campus_id,
            student_id=student_id,
            guardian_id=guardian_id,
            guardian_user_id=user_id,
            teacher_id=ctx.user.id,
        )
        ctx.db.add(row)
        ctx.db.flush()
    _add(ctx, row, body, user_id)
    return _conversation(ctx, row, family=False, may_write=True)


def _my_thread(ctx: Context, thread_id: UUID) -> Thread:
    row = ctx.db.get(Thread, thread_id, with_for_update=True)
    if (
        row is None
        or row.teacher_id != ctx.user.id
        or (row.guardian_id, row.student_id) not in _taught(ctx)
    ):
        raise not_found()
    return row


def my_thread(ctx: Context, thread_id: UUID) -> dict[str, Any]:
    return _conversation(ctx, _my_thread(ctx, thread_id), family=False, may_write=True)


def reply_teacher(ctx: Context, thread_id: UUID, body: str) -> dict[str, Any]:
    row = _my_thread(ctx, thread_id)
    reach.require_active_school(ctx, row.school_id)
    _add(ctx, row, body, row.guardian_user_id)
    return _conversation(ctx, row, family=False, may_write=True)


# Leaders


def _oversees(ctx: Context, school_id: UUID, campus_id: UUID) -> bool:
    return ctx.grants.allows("message.oversee", access.campus(school_id, campus_id))


def overseen(ctx: Context, school_id: UUID, cursor: str | None) -> dict[str, Any]:
    if not ctx.grants.holds_in_school("message.oversee", school_id):
        raise not_found()
    reach.enabled(ctx, school_id)
    campuses = [
        c
        for c, owner in ctx.grants.hierarchy.campus_schools.items()
        if owner == school_id and _oversees(ctx, school_id, c)
    ]
    query = select(Thread).where(Thread.school_id == school_id, Thread.campus_id.in_(campuses))
    rows, cursor = paging.page(ctx.db, query, Thread.id, cursor, 50)
    children = _child_names(ctx, rows)
    names = _names(ctx, {r.teacher_id for r in rows} | {r.guardian_user_id for r in rows})
    counts = dict(
        ctx.db.execute(
            select(ThreadMessage.thread_id, func.count())
            .where(ThreadMessage.thread_id.in_([r.id for r in rows]))
            .group_by(ThreadMessage.thread_id)
        )
        .tuples()
        .all()
    )
    items = [
        {
            "id": r.id,
            "student_name": children.get(r.student_id, ""),
            "guardian_name": names.get(r.guardian_user_id, ""),
            "teacher_name": names.get(r.teacher_id, ""),
            "last_at": r.last_at,
            "messages": counts.get(r.id, 0),
        }
        for r in rows
    ]
    return {"items": items, "next_cursor": cursor}


def open_thread(ctx: Context, thread_id: UUID, reason: str) -> dict[str, Any]:
    row = ctx.db.get(Thread, thread_id)
    if row is None or not _oversees(ctx, row.school_id, row.campus_id):
        raise not_found()
    reach.enabled(ctx, row.school_id)
    ctx.db.add(
        ThreadOpening(
            organization_id=ctx.organization.id, thread_id=row.id, by=ctx.user.id, reason=reason
        )
    )
    ctx.record(
        Event(
            "comm_thread.opened",
            target_type="conversation",
            target_id=row.id,
            school_id=row.school_id,
            campus_id=row.campus_id,
            new={"reason": reason},
        )
    )
    # Reading it does not mark anything as seen by the people in it.
    return _conversation(ctx, row, family=False, may_write=False, read=False)
