"""Monthly registers, percentages and low attendance (Story 6, research R2).

Everything is worked out when shown. A mark counts if its date is a school day for the section now,
and the student has a place there on that date now.
"""

from collections.abc import Collection
from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import case, func, select

from erp.adapters import spreadsheet
from erp.core.errors import invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import SectionInfo
from erp.modules.access import public as access
from erp.modules.attendance import reach, rules
from erp.modules.attendance.models import Mark, Register
from erp.modules.audit.public import Event
from erp.modules.students import public as students

LETTERS = {"present": "P", "absent": "A", "late": "L", "half_day": "H", "leave": "V"}


def _totals(statuses: list[str]) -> dict[str, Any]:
    attended, held = rules.halves(statuses)
    return {
        "attended": attended / 2,
        "held": held,
        "percentage": rules.percentage(attended, held),
    }


def month(ctx: Context, section_id: UUID, month: str) -> Any:
    return _month(ctx, reach.view_section(ctx, section_id), month)


def _month(ctx: Context, section: SectionInfo, month: str) -> dict[str, Any]:
    dates = rules.month_days(month)
    first, last = dates[0], dates[-1]
    days = reach.school_days(ctx, section.year)
    kinds = {d: reach.day_kind(days, section, d)[0] for d in dates}
    if all(kind == "outside_year" for kind in kinds.values()):
        raise invalid("month", "outside_dates")
    stays = students.stays(ctx, [section.id], first, last)
    people = students.people_of(ctx, section, stays)
    marked: set[date] = set()
    marks: dict[tuple[UUID, date], str] = {}
    rows = ctx.db.execute(
        select(Register.on, Mark.student_id, Mark.status)
        .outerjoin(Mark, Mark.register_id == Register.id)
        .where(Register.section_id == section.id, Register.on.between(first, last))
    )
    for on, student_id, status in rows:
        marked.add(on)
        if student_id:
            marks[(student_id, on)] = status
    result = []
    for person in people.values():
        own = [x for x in stays if x.student_id == person.id]
        shown = [
            marks.get((person.id, d))
            if kinds[d] == "school_day" and any(x.covers(d) for x in own)
            else None
            for d in dates
        ]
        result.append(
            {
                "student_id": person.id,
                "full_name": person.name,
                "roll_number": own[-1].roll_number,
                "marks": shown,
                **_totals([m for m in shown if m]),
            }
        )
    result.sort(key=lambda r: r["roll_number"] or 10_000)
    return {
        "section_id": section.id,
        "month": month,
        "days": [{"on": d, "day": kinds[d], "marked": d in marked} for d in dates],
        "students": result,
    }


def download(ctx: Context, section_id: UUID, month: str) -> bytes:
    section = reach.view_section(ctx, section_id)
    access.require(
        ctx.grants, "attendance.export", access.campus(section.school_id, section.campus_id)
    )
    ctx.require_confirmation()
    found = _month(ctx, section, month)
    days = found["days"]
    headings = ["Roll number", "Name", *(str(d["on"].day) for d in days)]
    headings += ["Attended", "Held", "Percentage"]
    offs = {"weekly_off": "-", "holiday": "*", "outside_year": ""}
    table: list[list[Any]] = [
        [
            row["roll_number"],
            row["full_name"],
            *(
                LETTERS[mark] if mark else offs.get(day["day"], "")
                for mark, day in zip(row["marks"], days, strict=True)
            ),
            row["attended"],
            row["held"],
            row["percentage"],
        ]
        for row in found["students"]
    ]
    notes = [
        [f"{section.label}, {month}, {section.year.name}"],
        ["P present, A absent, L late, H half day, V on leave, - day off, * holiday"],
        ["An empty day was not marked, or the student had no place."],
        ["Percentage: present and late are 1 day, half day is half, absent and leave are none."],
    ]
    ctx.record(
        Event(
            "attendance.downloaded",
            "success",
            "section",
            section.id,
            section.school_id,
            section.campus_id,
            new={
                "year": section.year.name,
                "class": section.class_name,
                "section": section.name,
                "month": month,
                "students": len(table),
            },
        )
    )
    return spreadsheet.write("Attendance", headings, table, ("Notes", notes))


def student(ctx: Context, student_id: UUID, year_id: UUID) -> Any:
    seen = reach.view_student(ctx, student_id)
    year = academics.find_year(ctx, year_id)
    if year.school_id != seen.admission.school_id:
        raise not_found()
    rows = ctx.db.execute(
        select(
            Register,
            Mark,
            students.had_place(Mark.student_id, Register.section_id, Register.on),
        )
        .join(Mark, Mark.register_id == Register.id)
        .where(Mark.student_id == student_id, Register.year_id == year_id)
        .order_by(Register.on.desc())
    ).all()
    sections = academics.sections(ctx, {r.section_id for r, _, _ in rows})
    days = reach.school_days(ctx, year)
    found = [
        {
            "on": register.on,
            "status": mark.status,
            "arrived_at": mark.arrived_at,
            "counts": placed
            and reach.day_kind(days, sections[register.section_id], register.on)[0] == "school_day",
        }
        for register, mark, placed in rows
    ]
    totals = _totals([str(d["status"]) for d in found if d["counts"]])
    return {"student_id": student_id, "year_id": year_id, **totals, "days": found}


def _ignored(
    ctx: Context,
    year_id: UUID,
    days: rules.SchoolDays,
    sections: dict[UUID, SectionInfo],
    student_ids: Collection[UUID] | None = None,
) -> list[UUID]:
    """Few registers fall on days that stopped being school days, so they are left out by name."""
    query = select(Register.id, Register.section_id, Register.on).where(Register.year_id == year_id)
    if student_ids is not None:  # a family must not wait for the registers of the whole school
        own = select(Mark.register_id).where(Mark.student_id.in_(student_ids))
        query = query.where(Register.id.in_(own))
    rows = ctx.db.execute(query).all()
    return [
        id_
        for id_, section_id, on in rows
        if reach.day_kind(days, sections[section_id], on)[0] != "school_day"
    ]


def totals(
    ctx: Context, year: academics.YearInfo, student_ids: Collection[UUID], until: date
) -> dict[UUID, dict[str, Any]]:
    """Attended and held days from the start of a year. The caller has checked who may see them."""
    days = reach.school_days(ctx, year)
    ignored = _ignored(ctx, year.id, days, academics.section_ids(ctx, year.id), student_ids)
    query = (
        select(
            Mark.student_id,
            func.sum(case(rules.HALVES, value=Mark.status, else_=0)),
            func.count(),
        )
        .join(Register, Register.id == Mark.register_id)
        .where(
            Register.year_id == year.id,
            Register.on <= until,
            Mark.student_id.in_(student_ids),
            students.had_place(Mark.student_id, Register.section_id, Register.on),
        )
        .group_by(Mark.student_id)
    )
    if ignored:
        query = query.where(Register.id.not_in(ignored))
    return {
        student_id: {
            "attended": half_days / 2,
            "held": held,
            "percent": rules.percentage(half_days, held),
        }
        for student_id, half_days, held in ctx.db.execute(query)
    }


def low(ctx: Context, campus_id: UUID, year_id: UUID, class_id: UUID | None = None) -> Any:
    """Present students below the school's limit, lowest first."""
    year = academics.find_year(ctx, year_id)
    scope = access.campus(year.school_id, campus_id)
    known = ctx.grants.hierarchy.campus_schools.get(campus_id) == year.school_id
    if not known or not ctx.grants.allows("attendance.view_all", scope):
        raise not_found()
    limit = reach.settings(ctx, year.school_id).low_percentage
    if limit is None:
        return {"limit": None, "students": []}
    everywhere = academics.section_ids(ctx, year_id)
    chosen = {
        i: x
        for i, x in everywhere.items()
        if x.campus_id == campus_id and class_id in (None, x.class_id)
    }
    now = min(max(academics.today(ctx), year.starts_on), year.ends_on)
    present = students.present_students(ctx, campus_id, now, list(chosen))
    days = reach.school_days(ctx, year)
    ignored = _ignored(ctx, year_id, days, everywhere)
    attended = func.sum(case(rules.HALVES, value=Mark.status, else_=0))
    query = (
        select(Mark.student_id, attended, func.count())
        .join(Register, Register.id == Mark.register_id)
        .where(
            Register.year_id == year_id,
            students.had_place(Mark.student_id, Register.section_id, Register.on),
        )
        .group_by(Mark.student_id)
        .having(attended * 100 < limit * 2 * func.count())
    )
    if ignored:
        query = query.where(Register.id.not_in(ignored))
    if class_id:
        query = query.where(Mark.student_id.in_(list(present)))
    result = []
    for student_id, half_days, held in ctx.db.execute(query):
        if student_id in present:
            person, section_id = present[student_id]
            section = chosen[section_id]
            result.append(
                {
                    "student_id": student_id,
                    "full_name": person.name,
                    "section_id": section_id,
                    "class_name": section.class_name,
                    "section_name": section.name,
                    "attended": half_days / 2,
                    "held": held,
                    "percentage": rules.percentage(half_days, held),
                }
            )
    result.sort(key=lambda r: (r["percentage"], r["full_name"]))
    return {"limit": limit, "students": result}
