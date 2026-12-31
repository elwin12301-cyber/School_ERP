"""Finding students (FR-020, research R9)."""

import base64
import binascii
import json
from typing import Any

from sqlalchemy import ColumnElement, and_, case, func, or_, select, tuple_

from erp.core.errors import invalid
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.students import describe, rules, visibility
from erp.modules.students import schemas as s
from erp.modules.students.models import Admission, Enrolment, Guardian, GuardianLink, Student

# The name as this person may see it: the kept one, if the student has joined another school.
NAME = case((Admission.latest, Student.search_name), else_=Admission.kept_search_name)


def _guardians(*conditions: ColumnElement[bool]) -> ColumnElement[bool]:
    return Student.id.in_(
        select(GuardianLink.student_id)
        .join(Guardian, Guardian.id == GuardianLink.guardian_id)
        .where(*conditions)
    )


def _may_see_contacts(ctx: Context) -> ColumnElement[bool]:
    return and_(Admission.latest, visibility.covered(ctx, "student.view_contacts"))


def _text(ctx: Context, text: str) -> ColumnElement[bool]:
    form, digits = rules.search_form(text), rules.digits(text)
    guardian = [Guardian.search_name.like(rules.like(form), escape="\\")]
    if len(digits) >= 4:
        guardian.append(Guardian.phone.like(f"%{digits}%"))
        guardian.append(Guardian.other_phone.like(f"%{digits}%"))
    return or_(
        NAME.like(rules.like(form), escape="\\"),
        Admission.number_key.like(rules.like(rules.number_key(text)), escape="\\"),
        and_(_may_see_contacts(ctx), _guardians(or_(*guardian))),
    )


def filtered(ctx: Context, wanted: s.StudentSearch) -> Any:
    query, now = visibility.query(ctx), academics.today(ctx)
    if wanted.text:
        query = query.where(_text(ctx, wanted.text))
    if wanted.school_id:
        query = query.where(Admission.school_id == wanted.school_id)
    if wanted.campus_id:
        query = query.where(Admission.campus_id == wanted.campus_id)
    if wanted.status == "upcoming":
        query = query.where(Admission.joined_on > now)
    elif wanted.status == "former":
        query = query.where(Admission.last_day < now)
    elif wanted.status == "present":
        query = query.where(
            Admission.joined_on <= now, or_(Admission.last_day.is_(None), Admission.last_day >= now)
        )
    placed = select(Enrolment.admission_id)
    if wanted.without_place:
        if not wanted.year_id:
            raise invalid("year_id", "required")
        query = query.where(
            Admission.id.not_in(placed.where(Enrolment.year_id == wanted.year_id)),
        )
    elif wanted.section_id or wanted.class_id or wanted.year_id:
        if wanted.section_id:
            placed = placed.where(Enrolment.section_id == wanted.section_id)
        elif wanted.class_id:
            chosen = academics.section_ids(ctx, wanted.year_id, wanted.class_id)
            placed = placed.where(Enrolment.section_id.in_(chosen.keys()))
        else:
            placed = placed.where(Enrolment.year_id == wanted.year_id)
        # In an earlier or later year, anyone who had a place counts. In this one, those of today.
        year = academics.find_year(ctx, wanted.year_id) if wanted.year_id else None
        if year is None or year.starts_on <= now <= year.ends_on:
            placed = placed.where(Enrolment.starts_on <= now, Enrolment.ends_on >= now)
        query = query.where(Admission.id.in_(placed))
    if wanted.incomplete:
        query = query.where(_may_see_contacts(ctx), ~_guardians(Guardian.phone.is_not(None)))
    return query


def _cursor(name: str, student_id: Any) -> str:
    return base64.urlsafe_b64encode(json.dumps([name, str(student_id)]).encode()).decode()


def find(ctx: Context, body: s.StudentSearch) -> Any:
    query = filtered(ctx, body)
    if body.cursor:
        try:
            name, student_id = json.loads(base64.urlsafe_b64decode(body.cursor))
        except ValueError, binascii.Error, TypeError:
            raise invalid("cursor", "invalid") from None
        query = query.where(tuple_(NAME, Student.id) > (name, student_id))
    rows = ctx.db.execute(query.order_by(NAME, Student.id).limit(body.limit + 1)).tuples().all()
    page = visibility.rights(ctx, rows[: body.limit])
    following = None
    if len(rows) > body.limit:
        last = page[-1]
        following = _cursor(rules.search_form(last.name), last.student.id)
    return {"items": describe.summaries(ctx, page), "next_cursor": following}


def count(ctx: Context, wanted: s.StudentSearch) -> int:
    found = filtered(ctx, wanted).with_only_columns(func.count())
    return ctx.db.scalar(found) or 0
