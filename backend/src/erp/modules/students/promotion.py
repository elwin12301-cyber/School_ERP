"""Moving a section to the next year (FR-025, FR-026, research R13)."""

from collections import Counter
from typing import Any
from uuid import UUID

from sqlalchemy import func, select

from erp.core.errors import AppError, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import SectionInfo, YearInfo
from erp.modules.access import public as access
from erp.modules.audit.public import Event
from erp.modules.students import admissions, describe, places, visibility
from erp.modules.students import schemas as s
from erp.modules.students.models import Enrolment


def _usable(ctx: Context, section: SectionInfo) -> bool:
    scope = access.campus(section.school_id, section.campus_id)
    return section.active and ctx.grants.allows("student.enrol", scope)


def _next_year(ctx: Context, section: SectionInfo, to_year_id: UUID, *, change: bool) -> YearInfo:
    year = academics.find_year(ctx, to_year_id)
    if year.school_id != section.school_id or year.starts_on <= section.year.starts_on:
        raise invalid("to_year_id", "unknown")
    return academics.change_year(ctx, year.id) if change else year


def _following(section: SectionInfo, options: list[SectionInfo]) -> UUID | None:
    """The next class of the same board that the next year offers."""
    later = [o for o in options if o.board_id == section.board_id and o.position > section.position]
    return min(later, key=lambda o: o.position).class_id if later else None


def _best(section: SectionInfo, options: list[SectionInfo], class_id: UUID | None) -> UUID | None:
    """The section with the same name and campus, or the first at the same campus."""
    same = [o for o in options if o.class_id == class_id]
    same.sort(key=lambda o: (o.campus_id != section.campus_id, o.name != section.name))
    return same[0].id if same else None


def plan(ctx: Context, section_id: UUID, to_year_id: UUID) -> Any:
    section = academics.sections(ctx, [section_id]).get(section_id)
    if section is None or not ctx.grants.allows(
        "student.enrol", access.campus(section.school_id, section.campus_id)
    ):
        raise not_found()
    year = _next_year(ctx, section, to_year_id, change=False)
    known = academics.section_ids(ctx, year.id)
    options = [o for o in known.values() if _usable(ctx, o)]
    following = _following(section, [o for o in known.values() if o.active])
    present = places.on_day(ctx, section, section.year.ends_on)
    seen = visibility.many(ctx, present.keys())
    decided = {
        row.student_id: row
        for row in ctx.db.scalars(
            select(Enrolment)
            .where(Enrolment.year_id == year.id, Enrolment.student_id.in_(present.keys()))
            .order_by(Enrolment.starts_on.desc())
        )
    }
    counts = dict(
        ctx.db.execute(
            select(Enrolment.section_id, func.count())
            .where(Enrolment.section_id.in_(known.keys()))
            .group_by(Enrolment.section_id)
        )
        .tuples()
        .all()
    )
    students = []
    for x in sorted(
        seen.values(), key=lambda x: (present[x.student.id].roll_number or 10_000, x.name)
    ):
        place = decided.get(x.student.id)
        done = place is not None or x.admission.last_day is not None or not x.latest
        decision = None if done else "promote" if following else "not_continue"
        students.append(
            {
                "student_id": x.student.id,
                "full_name": x.name,
                "enrolment_id": present[x.student.id].id,
                "decision": decision,
                "section_id": _best(section, options, following) if decision == "promote" else None,
                "decided": describe.place(place, known[place.section_id]) if place else None,
                "leaves_on": x.admission.last_day,
            }
        )
    return {
        "section_id": section.id,
        "to_year_id": year.id,
        "last_class": following is None,
        "students": students,
        "sections": [
            {
                "id": o.id,
                "class_name": o.class_name,
                "section_name": o.name,
                "campus_id": o.campus_id,
                "is_next_class": o.class_id == following,
                "is_same_class": o.class_id == section.class_id,
                "capacity": o.capacity,
                "students": counts.get(o.id, 0),
            }
            for o in options
        ],
    }


def save(ctx: Context, section_id: UUID, body: s.Promotion) -> Any:
    """All the decisions or none. The present year changes only for those who leave earlier."""
    section = academics.sections(ctx, [section_id]).get(section_id)
    if section is None:
        raise not_found()
    scope = access.campus(section.school_id, section.campus_id)
    if not ctx.grants.allows("student.enrol", scope):
        raise not_found()
    visibility.require_open(ctx, section.school_id, section.campus_id)
    year = _next_year(ctx, section, body.to_year_id, change=True)
    present = places.on_day(ctx, section, section.year.ends_on)
    ids = [d.student_id for d in body.decisions]
    if len(set(ids)) != len(ids) or not set(ids) <= present.keys():
        raise invalid("decisions", "unknown")
    options = academics.section_ids(ctx, year.id)
    counts: Counter[str] = Counter()
    problems, used = [], set()
    for decision in body.decisions:
        try:
            with ctx.db.begin_nested():
                _decide(ctx, section, year, decision, options)
                counts[decision.decision] += 1
                if decision.section_id and decision.decision != "not_continue":
                    used.add(decision.section_id)
        except AppError as error:
            code = next(iter(error.fields.values()), error.code) if error.status == 422 else None
            problems.append({"student_id": decision.student_id, "code": code or error.code})
    full = [
        i for i in used if not places.check_seats(ctx, options[i], 0, options[i].year.starts_on)
    ]
    left = places.undecided(ctx, section.year.id, year.id, section.year.ends_on)
    if problems and not body.preview:
        raise AppError(
            409, "conflict", fields={p["student_id"]: p["code"] for p in _text(problems)}
        )
    result = {
        "saved": not body.preview,
        "promoted": counts["promote"],
        "repeated": counts["repeat"],
        "not_continuing": counts["not_continue"],
        "undecided": len(left & present.keys()),
        "full_sections": full,
        "problems": problems,
    }
    ctx.record(
        Event(
            "promotion.saved",
            "success",
            "section",
            section.id,
            section.school_id,
            section.campus_id,
            new={**result, "year": year.name, "section": section.label},
        )
    )
    if body.preview:
        ctx.db.rollback()
    return result


def _text(problems: list[dict[str, Any]]) -> list[dict[str, str]]:
    return [{k: str(v) for k, v in p.items()} for p in problems]


def _decide(
    ctx: Context,
    section: SectionInfo,
    year: YearInfo,
    decision: s.PromotionDecision,
    options: dict[UUID, SectionInfo],
) -> None:
    seen = visibility.many(ctx, [decision.student_id]).get(decision.student_id)
    if seen is None or not seen.latest:
        raise invalid("student_id", "unknown")
    access.require(ctx.grants, "student.enrol", seen.scope)
    if decision.decision == "not_continue":
        if not decision.leaving_reason:
            raise invalid("leaving_reason", "required")
        admissions.end_admission(
            ctx, seen, seen.admission, section.year.ends_on, decision.leaving_reason, None
        )
        return
    target = options.get(decision.section_id) if decision.section_id else None
    if target is None or not _usable(ctx, target):
        raise invalid("section_id", "unknown")
    if (target.class_id == section.class_id) != (decision.decision == "repeat"):
        raise invalid("section_id", "wrong_class")
    places.place(
        ctx,
        target,
        [seen],
        year.starts_on,
        over_capacity=True,
        decision=decision.decision,
    )
