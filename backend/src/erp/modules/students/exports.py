"""Downloads of lists (FR-021). Only what the person may see, and always recorded."""

from typing import Any

from sqlalchemy import select

from erp.adapters import spreadsheet
from erp.core.errors import AppError, invalid
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.audit.public import Event
from erp.modules.students import describe, restricted, rules, search, settings, visibility
from erp.modules.students import schemas as s
from erp.modules.students.models import Guardian, GuardianLink, House
from erp.modules.students.visibility import Seen

MAX_STUDENTS = 10_000
HEADINGS = {
    "admission_number": "Admission number",
    "class": "Class",
    "section": "Section",
    "roll_number": "Roll number",
    "status": "Status",
    "joined_on": "Joining date",
    "house": "House",
    "born_on": "Date of birth",
    "gender": "Gender",
    "mother_tongue": "Mother tongue",
    "nationality": "Nationality",
    "previous_school": "Previous school",
    "address": "Address",
    "guardians": "Guardians",
    "pen": "PEN",
    "apaar_id": "APAAR ID",
    "social_category": "Social category",
}
PERSONAL = {"joined_on", "born_on", "gender", "mother_tongue", "nationality", "previous_school"}
CONTACTS = {"address", "guardians"}


def _allowed(column: str, seen: Seen, offered: dict[Any, list[str]]) -> bool:
    if column in PERSONAL:
        return seen.personal
    if column in CONTACTS:
        return seen.contacts
    if column in settings.REPORTING:
        school = seen.admission.school_id
        return seen.restricted and seen.latest and column in offered[school]
    return True


def download(ctx: Context, body: s.Export) -> bytes:
    ctx.require_confirmation()
    condition = visibility.covered(ctx, "student.export")
    query = search.filtered(ctx, body.filter).where(condition).order_by(search.NAME)
    rows = ctx.db.execute(query.limit(MAX_STUDENTS + 1)).tuples().all()
    if len(rows) > MAX_STUDENTS:
        raise AppError(422, "file_refused", fields={"file": "too_many_rows"})
    seen = visibility.rights(ctx, rows)
    offered = {i: settings.reporting(ctx, i) for i in {x.admission.school_id for x in seen}}
    wanted = [str(c) for c in body.columns]
    for column in wanted:
        if seen and not any(_allowed(column, x, offered) for x in seen):
            raise invalid("columns", "not_allowed")
    table = _table(ctx, seen, wanted, offered)
    _record(ctx, body.filter, wanted, seen)
    return spreadsheet.write("Students", ["Name", *(HEADINGS[c] for c in wanted)], table)


def _table(
    ctx: Context, seen: list[Seen], columns: list[str], offered: dict[Any, list[str]]
) -> list[list[Any]]:
    ids = [x.student.id for x in seen]
    now = academics.today(ctx)
    places = describe.present_places(ctx, [x.admission.id for x in seen], now)
    sections = academics.sections(ctx, {p.section_id for p in places.values()})
    houses = dict(ctx.db.execute(select(House.id, House.name)).tuples().all())
    hidden = restricted.of(ctx, ids) if set(columns) & set(settings.REPORTING) else {}
    contacts: dict[Any, list[str]] = {}
    if "guardians" in columns:
        for link, guardian in ctx.db.execute(
            select(GuardianLink, Guardian)
            .join(Guardian, Guardian.id == GuardianLink.guardian_id)
            .where(GuardianLink.student_id.in_(ids))
            .order_by(GuardianLink.is_main.desc())
        ):
            text = f"{guardian.full_name} ({link.relationship}) {guardian.phone or ''}".strip()
            contacts.setdefault(link.student_id, []).append(text)
    table = []
    for x in seen:
        place = places.get(x.admission.id)
        section = sections[place.section_id] if place else None
        student, admission = x.student, x.admission
        values: dict[str, Any] = {
            "admission_number": admission.number,
            "class": section.class_name if section else None,
            "section": section.name if section else None,
            "roll_number": place.roll_number if place else None,
            "status": rules.status(admission.joined_on, admission.last_day, now),
            "joined_on": admission.joined_on,
            "house": houses.get(admission.house_id) if admission.house_id else None,
            "born_on": x.born_on,
            "gender": x.gender,
            "guardians": "; ".join(contacts.get(student.id, [])),
        }
        for column in ("mother_tongue", "nationality", "previous_school", "address"):
            values[column] = getattr(student, column) if x.latest else None
        for column in settings.REPORTING:
            values[column] = getattr(hidden.get(student.id), column, None)
        table.append([x.name, *(values[c] if _allowed(c, x, offered) else None for c in columns)])
    return table


def _record(ctx: Context, wanted: s.StudentSearch, columns: list[str], seen: list[Seen]) -> None:
    """One event for each school, so that each school's own history shows it."""
    schools: set[Any] = {x.admission.school_id for x in seen} or {wanted.school_id}
    for school_id in schools:
        ctx.record(
            Event(
                "student_export.downloaded",
                "success",
                "school" if school_id else None,
                school_id,
                school_id,
                wanted.campus_id,
                new={
                    "columns": columns,
                    "students": sum(x.admission.school_id == school_id for x in seen),
                    "status": wanted.status,
                    **_names(ctx, wanted),
                },
            )
        )


def _names(ctx: Context, wanted: s.StudentSearch) -> dict[str, Any]:
    if wanted.section_id:
        section = academics.sections(ctx, [wanted.section_id]).get(wanted.section_id)
        if section:
            return {"year": section.year.name, "class": section.class_name, "section": section.name}
    if wanted.year_id:
        return {"year": academics.find_year(ctx, wanted.year_id).name}
    return {}
