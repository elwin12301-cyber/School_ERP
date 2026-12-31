"""Turns what a person may see into answers. Anything else is left out here."""

from collections.abc import Collection, Iterable
from datetime import date
from pathlib import PurePosixPath
from typing import Any
from uuid import UUID

from sqlalchemy import func, select

from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.students import rules
from erp.modules.students.models import (
    Admission,
    Enrolment,
    Guardian,
    GuardianLink,
    House,
    Student,
)
from erp.modules.students.visibility import Seen


def photo(student: Student) -> str | None:
    return PurePosixPath(student.photo_file_key).stem if student.photo_file_key else None


def place(row: Enrolment, section: academics.SectionInfo) -> dict[str, Any]:
    return {
        "id": row.id,
        "admission_id": row.admission_id,
        "year_id": row.year_id,
        "year_name": section.year.name,
        "section_id": section.id,
        "class_name": section.class_name,
        "section_name": section.name,
        "campus_id": section.campus_id,
        "starts_on": row.starts_on,
        "ends_on": row.ends_on,
        "roll_number": row.roll_number,
        "version": row.version,
    }


def present_places(
    ctx: Context, admission_ids: Collection[UUID], day: date
) -> dict[UUID, Enrolment]:
    """The place on a day by admission. Without one, the next place that is already arranged."""
    result: dict[UUID, Enrolment] = {}
    rows = ctx.db.scalars(
        select(Enrolment)
        .where(Enrolment.admission_id.in_(admission_ids), Enrolment.ends_on >= day)
        .order_by(Enrolment.starts_on)
    )
    for row in rows:
        result.setdefault(row.admission_id, row)
    return result


def _status(ctx: Context, admission: Admission) -> str:
    return rules.status(admission.joined_on, admission.last_day, academics.today(ctx))


def summaries(
    ctx: Context, seen: Iterable[Seen], places: dict[UUID, Enrolment] | None = None
) -> list[dict[str, Any]]:
    """Short entries for lists. `places` gives the places to show instead of today's."""
    seen = list(seen)
    if places is None:
        places = present_places(ctx, [s.admission.id for s in seen], academics.today(ctx))
    sections = academics.sections(ctx, {p.section_id for p in places.values()})
    houses = dict(
        ctx.db.execute(
            select(House.id, House.name).where(House.id.in_({s.admission.house_id for s in seen}))
        )
        .tuples()
        .all()
    )
    main, reachable = _main_contacts(ctx, [s.student.id for s in seen if s.contacts])
    return [
        {
            "id": s.student.id,
            "full_name": s.name,
            "photo": photo(s.student) if s.latest else None,
            "status": _status(ctx, s.admission),
            "school_id": s.admission.school_id,
            "campus_id": s.admission.campus_id,
            "admission_number": s.admission.number,
            "place": place(row, sections[row.section_id])
            if (row := places.get(s.admission.id))
            else None,
            "house_name": houses.get(s.admission.house_id) if s.admission.house_id else None,
            "birthday": f"{s.born_on:%m-%d}" if s.birthday and s.born_on else None,
            "main_contact": main.get(s.student.id),
            "incomplete": s.contacts and s.student.id not in reachable,
        }
        for s in seen
    ]


def _main_contacts(
    ctx: Context, student_ids: Collection[UUID]
) -> tuple[dict[UUID, dict[str, Any]], set[UUID]]:
    main, reachable = {}, set()
    rows = ctx.db.execute(
        select(GuardianLink, Guardian)
        .join(Guardian, Guardian.id == GuardianLink.guardian_id)
        .where(GuardianLink.student_id.in_(student_ids))
    )
    for link, guardian in rows:
        if guardian.phone:
            reachable.add(link.student_id)
        if link.is_main:
            main[link.student_id] = {
                "full_name": guardian.full_name,
                "relationship": link.relationship,
                "phone": guardian.phone,
            }
    return main, reachable


def guardian_links(ctx: Context, student_id: UUID) -> list[dict[str, Any]]:
    rows = ctx.db.execute(
        select(GuardianLink, Guardian)
        .join(Guardian, Guardian.id == GuardianLink.guardian_id)
        .where(GuardianLink.student_id == student_id)
        .order_by(GuardianLink.is_main.desc(), GuardianLink.created_at, GuardianLink.id)
    ).all()
    children = dict(
        ctx.db.execute(
            select(GuardianLink.guardian_id, func.count())
            .where(GuardianLink.guardian_id.in_({g.id for _, g in rows}))
            .group_by(GuardianLink.guardian_id)
        )
        .tuples()
        .all()
    )
    return [guardian_link(link, guardian, children[guardian.id] - 1) for link, guardian in rows]


def guardian_link(link: GuardianLink, guardian: Guardian, shared_with: int) -> dict[str, Any]:
    return {
        "id": link.id,
        "guardian": guardian,
        "relationship": link.relationship,
        "is_main": link.is_main,
        "is_emergency": link.is_emergency,
        "shared_with": shared_with,
        "version": link.version,
    }


def admission(ctx: Context, row: Admission, *, restricted: bool = False) -> dict[str, Any]:
    certificate = None
    if row.certificate_number:
        certificate = {
            "number": row.certificate_number,
            "issued_on": row.certificate_issued_on,
            "document_id": row.certificate_document_id if restricted else None,
        }
    return {
        "id": row.id,
        "school_id": row.school_id,
        "school_name": ctx.grants.hierarchy.school_names[row.school_id],
        "campus_id": row.campus_id,
        "number": row.number,
        "joined_on": row.joined_on,
        "last_day": row.last_day,
        "status": _status(ctx, row),
        "house_id": row.house_id,
        "leaving_reason": row.leaving_reason,
        "leaving_note": row.leaving_note,
        "certificate": certificate,
        "other_school": False,
        "version": row.version,
    }


def _elsewhere(ctx: Context, row: Admission) -> dict[str, Any]:
    """An admission at a school the person has no access to: only where and when."""
    empty = (
        "campus_id",
        "number",
        "house_id",
        "leaving_reason",
        "leaving_note",
        "certificate",
    )
    return {**admission(ctx, row), **dict.fromkeys(empty), "other_school": True}


def student(ctx: Context, seen: Seen) -> dict[str, Any]:
    """Everything the person may see of one student, except restricted details and documents."""
    row = seen.student
    admissions: list[dict[str, Any]] = []
    places: list[dict[str, Any]] = []
    if seen.personal:
        query = select(Admission).where(Admission.student_id == row.id)
        open_ids = []
        for item in ctx.db.scalars(query.order_by(Admission.joined_on.desc())):
            if ctx.grants.holds_in_school("student.view_personal", item.school_id):
                open_ids.append(item.id)
                admissions.append(admission(ctx, item, restricted=seen.restricted))
            elif seen.latest:
                admissions.append(_elsewhere(ctx, item))
        rows = ctx.db.scalars(
            select(Enrolment)
            .where(Enrolment.admission_id.in_(open_ids))
            .order_by(Enrolment.starts_on.desc())
        ).all()
        sections = academics.sections(ctx, {r.section_id for r in rows})
        places = [place(r, sections[r.section_id]) for r in rows]
    personal = None
    if seen.personal:
        details = ("mother_tongue", "nationality", "previous_school")
        personal = {
            "born_on": seen.born_on,
            "gender": seen.gender,
            **{f: getattr(row, f) if seen.latest else None for f in details},
        }
    contacts = None
    if seen.contacts:
        contacts = {"address": row.address, "guardians": guardian_links(ctx, row.id)}
    summary = summaries(ctx, [seen])[0]
    may = {
        "see_personal": seen.personal,
        "see_contacts": seen.contacts,
        "see_restricted": seen.restricted,
        "change": ctx.grants.allows("student.manage", seen.scope),
        "enrol": ctx.grants.allows("student.enrol", seen.scope),
    }
    kept = ("id", "full_name", "photo", "status", "birthday", "place", "admission_number")
    return {
        **{k: summary[k] for k in kept},
        "personal": personal,
        "contacts": contacts,
        "admissions": admissions,
        "places": places,
        "earlier_only": not seen.latest,
        "can": [name for name, allowed in may.items() if allowed],
        "version": row.version,
    }
