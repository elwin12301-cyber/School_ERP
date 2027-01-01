"""Giving and withdrawing access (Stories 1 and 8, FR-001, FR-006)."""

from collections.abc import Collection
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import select

from erp.core import clock
from erp.core.errors import conflict, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import SectionInfo
from erp.modules.access import public as access
from erp.modules.audit.public import changes
from erp.modules.identity import guardians as guardian_accounts
from erp.modules.identity import public as identity
from erp.modules.portal import notices, reach
from erp.modules.portal import schemas as s
from erp.modules.portal.models import PortalAccess
from erp.modules.students import public as students
from erp.modules.students.public import GuardianInfo, Seen


def _rows(ctx: Context, student_ids: Collection[UUID]) -> dict[tuple[UUID, UUID], PortalAccess]:
    query = select(PortalAccess).where(PortalAccess.student_id.in_(student_ids))
    return {(r.student_id, r.guardian_id): r for r in ctx.db.scalars(query)}


def _adult(ctx: Context, seen: Seen) -> bool:
    born, now = seen.born_on, academics.today(ctx)
    if not born:
        return False
    birthday_ahead = (now.month, now.day) < (born.month, born.day)
    return bool(now.year - born.year - birthday_ahead >= 18)


def described(ctx: Context, found: Collection[Seen], *, main_only: bool = False) -> Any:
    """Guardians of students, with the state of the access of each."""
    people = students.guardians_of(ctx, found)
    rows = _rows(ctx, people)
    users = identity.get_users(ctx.db, {r.user_id for r in rows.values()})
    signed = guardian_accounts.last_sign_ins(ctx, set(users))
    result = []
    for seen in found:
        for g in people.get(seen.student.id, []):
            row = rows.get((seen.student.id, g.id))
            if main_only and not g.is_main and row is None:
                continue
            user = users[row.user_id] if row else None
            if row is None:
                state = "no_access"
            elif row.status == "withdrawn":
                state = "withdrawn"
            elif reach.ended(ctx, seen.admission.last_day):
                state = "ended"
            else:
                state = "waiting" if user and user.status == "invited" else "active"
            result.append(
                {
                    "student_id": seen.student.id,
                    "student_name": seen.name,
                    "guardian_id": g.id,
                    "guardian_name": g.name,
                    "relationship": g.relationship,
                    "is_main": g.is_main,
                    "state": state,
                    "fees": row.fees if row else False,
                    "username": user.username if user else None,
                    "last_sign_in": signed.get(row.user_id) if row else None,
                    "adult": _adult(ctx, seen),
                    "phone_missing": not g.phone,
                    "version": row.version if row else 0,
                }
            )
    return result


def _see(ctx: Context, student_id: UUID) -> Seen:
    seen = students.see(ctx, student_id)
    if not ctx.grants.allows("portal.view", seen.scope) or not seen.contacts:
        raise not_found()
    return seen


def _section(ctx: Context, section_id: UUID) -> tuple[SectionInfo, list[Seen]]:
    """A section, for its class teacher and for people who may see contacts there."""
    section = academics.sections(ctx, [section_id]).get(section_id)
    if section is None:
        raise not_found()
    scope = access.campus(section.school_id, section.campus_id)
    teacher = any(w.section_id == section_id and w.class_teacher for w in academics.own_work(ctx))
    everyone = all(
        ctx.grants.allows(c, scope) for c in ("student.view_all", "student.view_contacts")
    )
    if not ctx.grants.allows("portal.view", scope) or not (teacher or everyone):
        raise not_found()
    return section, [x for x in students.in_section(ctx, section) if x.contacts]


def of_student(ctx: Context, student_id: UUID) -> Any:
    return described(ctx, [_see(ctx, student_id)])


def of_section(ctx: Context, section_id: UUID) -> Any:
    return described(ctx, _section(ctx, section_id)[1], main_only=True)


def _require_notice(ctx: Context, school_id: UUID) -> None:
    if school_id not in notices.newest(ctx, [school_id]):
        raise conflict("notice_missing")


def _give(ctx: Context, seen: Seen, guardian: GuardianInfo, fees: bool) -> None:
    """Give access, or give it again. One account serves all children of a guardian."""
    query = select(PortalAccess).where(PortalAccess.guardian_id == guardian.id)
    earlier = ctx.db.scalars(query).all()
    row = next((r for r in earlier if r.student_id == seen.student.id), None)
    now = clock.now()
    if row is None:
        user_id = earlier[0].user_id if earlier else guardian_accounts.create(ctx, guardian.name)
        row = PortalAccess(
            id=uuid7(),
            organization_id=ctx.organization.id,
            student_id=seen.student.id,
            guardian_id=guardian.id,
            user_id=user_id,
            version=0,
        )
        ctx.db.add(row)
    row.status, row.ended_at = "active", None
    row.given_by, row.given_at, row.fees = ctx.user.id, now, fees
    row.version += 1
    ctx.db.flush()
    new = {"guardian": guardian.name, "fees": fees, "status": "active"}
    students.record(ctx, seen, "portal_access.given", new=new)


def _change(
    ctx: Context, student_id: UUID, guardian_id: UUID, *, closed: bool = False
) -> tuple[Seen, GuardianInfo]:
    _see(ctx, student_id)
    seen = students.change(ctx, student_id, "portal.manage", closed=closed)
    access.require(ctx.grants, "student.view_contacts", seen.scope)
    found = students.guardians_of(ctx, [seen]).get(student_id, [])
    guardian = next((g for g in found if g.id == guardian_id), None)
    if guardian is None:
        raise not_found()
    return seen, guardian


def _one(ctx: Context, seen: Seen, guardian_id: UUID) -> Any:
    return next(x for x in described(ctx, [seen]) if x["guardian_id"] == guardian_id)


def save(ctx: Context, student_id: UUID, guardian_id: UUID, body: s.PortalAccessSave) -> Any:
    seen, guardian = _change(ctx, student_id, guardian_id)
    row = _rows(ctx, [student_id]).get((student_id, guardian_id))
    if (row.version if row else 0) != body.version:
        raise conflict("changed")
    if row is None or row.status == "withdrawn":
        _require_notice(ctx, seen.admission.school_id)
        noted = students.contact_notes(ctx, [student_id])
        if noted and not (body.note_seen and seen.restricted):
            raise conflict("restricted_note")
        _give(ctx, seen, guardian, body.fees)
    elif row.fees != body.fees:
        old, new = changes({"fees": row.fees}, {"fees": body.fees})
        row.fees = body.fees
        row.version += 1
        ctx.db.flush()
        new = {"guardian": guardian.name, **new}
        students.record(ctx, seen, "portal_access.changed", old=old, new=new)
    return _one(ctx, seen, guardian_id)


def end(ctx: Context, student_id: UUID, guardian_id: UUID, body: s.PortalAccessEnd) -> Any:
    """Also while the school is suspended, because its families still see the portal."""
    seen, guardian = _change(ctx, student_id, guardian_id, closed=True)
    row = _rows(ctx, [student_id]).get((student_id, guardian_id))
    if row is None:
        raise not_found()
    if row.version != body.version:
        raise conflict("changed")
    if row.status != "active":
        raise conflict("status_conflict")
    row.status, row.ended_at = "withdrawn", clock.now()
    row.version += 1
    ctx.db.flush()
    others = select(PortalAccess.id).where(
        PortalAccess.user_id == row.user_id, PortalAccess.status == "active"
    )
    if ctx.db.scalars(others).first() is None:
        guardian_accounts.close(ctx, row.user_id)
    new = {"guardian": guardian.name, "status": "withdrawn"}
    students.record(ctx, seen, "portal_access.ended", new=new)
    return _one(ctx, seen, guardian_id)


def give_section(ctx: Context, section_id: UUID, body: s.SectionAccessGive) -> Any:
    """Access for the main contact of every student. Unclear cases are left for a person."""
    section, found = _section(ctx, section_id)
    scope = access.campus(section.school_id, section.campus_id)
    access.require(ctx.grants, "portal.manage", scope)
    if section.school_id not in ctx.grants.hierarchy.active_schools:
        raise conflict("school_suspended")
    _require_notice(ctx, section.school_id)
    if not body.preview:
        students.lock(ctx, [x.student.id for x in found])
        section, found = _section(ctx, section_id)
    ids = [x.student.id for x in found]
    people, rows = students.guardians_of(ctx, found), _rows(ctx, ids)
    noted = students.contact_notes(ctx, ids)
    chosen: list[tuple[Seen, GuardianInfo]] = []
    left_out = []
    for seen in found:
        main = next((g for g in people[seen.student.id] if g.is_main), None)
        row = rows.get((seen.student.id, main.id)) if main else None
        if main is None:
            reason = "no_main_contact"
        elif row is not None:  # also when it was withdrawn, which someone decided on purpose
            reason = "already_given"
        elif seen.student.id in noted:
            reason = "restricted_note"
        elif not main.phone:
            reason = "phone_missing"
        else:
            chosen.append((seen, main))
            continue
        who = {"student_id": seen.student.id, "student_name": seen.name}
        left_out.append({**who, "reason": reason})
    if not body.preview:
        for seen, main in chosen:
            _give(ctx, seen, main, body.fees)
    wanted = {(seen.student.id, main.id) for seen, main in chosen}
    given = [
        x
        for x in described(ctx, [seen for seen, _ in chosen])
        if (x["student_id"], x["guardian_id"]) in wanted
    ]
    return {"saved": not body.preview, "given": given, "left_out": left_out}


def active_children(
    ctx: Context, guardian_ids: Collection[UUID], school_id: UUID
) -> dict[UUID, tuple[PortalAccess, GuardianInfo, list[Seen]]]:
    """Guardians with access to a child at the school, where the person may print letters."""
    query = select(PortalAccess).where(
        PortalAccess.guardian_id.in_(guardian_ids), PortalAccess.status == "active"
    )
    rows = ctx.db.scalars(query).all()
    seen = {
        i: x
        for i, x in students.many(ctx, {r.student_id for r in rows}).items()
        if x.contacts
        and x.admission.school_id == school_id
        and ctx.grants.allows("portal.manage", x.scope)
        and not reach.ended(ctx, x.admission.last_day)
    }
    people = students.guardians_of(ctx, list(seen.values()))
    result: dict[UUID, tuple[PortalAccess, GuardianInfo, list[Seen]]] = {}
    for row in rows:
        info = next((g for g in people.get(row.student_id, []) if g.id == row.guardian_id), None)
        if info is None:
            continue
        result.setdefault(row.guardian_id, (row, info, []))[2].append(seen[row.student_id])
    return result
