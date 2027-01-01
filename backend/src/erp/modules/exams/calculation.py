"""Works out the results of a section from its marks (Story 3, FR-013 to FR-019).

`rules` holds the formulas. This file collects what they need, and nothing here saves anything.
"""

import hashlib
import json
from collections import defaultdict
from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import select

from erp.core.errors import invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import SectionInfo
from erp.modules.attendance import public as attendance
from erp.modules.exams import listing, plans, rules, setup
from erp.modules.exams.listing import Key, Listing
from erp.modules.exams.models import (
    AreaGrade,
    CoScholasticArea,
    Exam,
    ExamMark,
    Publication,
    ReportCard,
    StudentAssessment,
)
from erp.modules.exams.plans import ClassPlan
from erp.modules.organizations import public as organizations
from erp.modules.students import public as students


@dataclass(frozen=True)
class Period:
    kind: str
    id: UUID
    name: str
    last_day: date
    exams: list[Exam]


def period(
    ctx: Context, section: SectionInfo, plan: ClassPlan | None, kind: str, period_id: UUID
) -> Period:
    """An exam, term or year of a class, with the exams that count in it."""
    if plan is None:
        raise not_found()
    exams = [e for e in setup.exams_of(ctx, section.year.id) if e.id in plan.weights]
    if kind == "exam":
        for exam in exams:
            if exam.id == period_id:
                return Period(kind, exam.id, exam.name, exam.ends_on, [exam])
        raise not_found()
    counting = [e for e in exams if plan.weights[e.id] > 0]
    if kind == "term":
        for term in academics.terms_of(ctx, section.year.id):
            if term.id == period_id:
                inside = [e for e in counting if e.term_id == term.id]
                return Period(kind, term.id, term.name, term.ends_on, inside)
        raise not_found()
    if period_id != section.year.id:
        raise not_found()
    return Period(kind, period_id, section.year.name, section.year.ends_on, counting)


def marks_of(
    ctx: Context, exam_ids: Collection[UUID], student_ids: Collection[UUID]
) -> dict[UUID, dict[str, tuple[str, int | None]]]:
    """Marks of each student by part, without those that were taken away."""
    row = ExamMark
    found: dict[UUID, dict[str, tuple[str, int | None]]] = defaultdict(dict)
    query = select(row.student_id, row.exam_part_id, row.state, row.value).where(
        row.exam_id.in_(exam_ids), row.student_id.in_(student_ids), row.state != "empty"
    )
    for student_id, part_id, state, value in ctx.db.execute(query):
        found[student_id][str(part_id)] = (state, value)
    return found


def latest_cards(
    ctx: Context,
    kind: str,
    period_id: UUID,
    *,
    section_id: UUID | None = None,
    student_ids: Collection[UUID] | None = None,
) -> dict[UUID, ReportCard]:
    """The current report card of each student."""
    card = ReportCard
    query = (
        select(card)
        .distinct(card.student_id)
        .where(card.kind == kind, card.period_id == period_id)
        .order_by(card.student_id, card.revision.desc())
    )
    if section_id:
        query = query.join(Publication, Publication.id == card.publication_id).where(
            Publication.section_id == section_id
        )
    if student_ids is not None:
        query = query.where(card.student_id.in_(student_ids))
    return {c.student_id: c for c in ctx.db.scalars(query)}


@dataclass
class Result:
    period: Period
    rules: dict[str, Any]
    contents: dict[UUID, dict[str, Any]]  # of students without a report card
    notices: dict[UUID, list[str]]
    missing: list[dict[str, Any]] = field(default_factory=list)  # sheets
    required_missing: int = 0
    published: int = 0

    @property
    def digest(self) -> str:
        """Changes if anything that would be published changes (research R7)."""
        everything = [self.rules, {str(k): v for k, v in self.contents.items()}, self.missing]
        text = json.dumps(everything, sort_keys=True, default=str)
        return hashlib.sha256(text.encode()).hexdigest()


def _rules(
    ctx: Context, plan: ClassPlan, period: Period, names: Mapping[UUID, str]
) -> dict[str, Any]:
    """Everything the calculation uses, in the form in which a publication keeps it."""
    row = plan.row
    scale_ids = [i for i in (row.scale_id, row.area_scale_id) if i]
    bands = setup.bands(ctx, scale_ids)
    areas = {
        a.id: a.name
        for a in ctx.db.scalars(
            select(CoScholasticArea).where(CoScholasticArea.id.in_(plan.area_ids))
        )
    }
    settings = setup.settings(ctx, row.school_id)
    return {
        "kind": period.kind,
        "pass_percent": row.pass_percent,
        "decimals": row.decimals,
        "bands": [{"grade": b.grade, "from_percent": b.from_percent} for b in bands[row.scale_id]],
        "subjects": [
            {
                "id": str(x.class_subject_id),
                "name": names[x.class_subject_id],
                "counted": x.counted,
            }
            for x in plan.subjects
        ],
        "exams": [
            {
                "id": str(e.id),
                "name": e.name,
                "weight": plan.weights[e.id],
                "subjects": {
                    str(x.class_subject_id): [
                        {
                            "id": str(p.id),
                            "name": p.name,
                            "maximum": p.maximum,
                            "pass_mark": p.pass_mark,
                        }
                        for p in plan.parts[(e.id, x.class_subject_id)]
                    ]
                    for x in plan.subjects
                    if plan.parts.get((e.id, x.class_subject_id))
                },
            }
            for e in period.exams
        ],
        "areas": [{"id": str(i), "name": areas[i]} for i in plan.area_ids],
        "area_grades": [b.grade for b in bands[row.area_scale_id]] if row.area_scale_id else [],
        "card": settings.card,
        "ranks": settings.ranks,
        "scale_ids": [str(i) for i in scale_ids],
        "students": {},
    }


def assessments(
    ctx: Context, year_class_id: UUID, kind: str, period_id: UUID, student_ids: Collection[UUID]
) -> dict[UUID, tuple[StudentAssessment, dict[UUID, str]]]:
    """Remarks, and grades by area."""
    row = StudentAssessment
    rows = ctx.db.scalars(
        select(row).where(
            row.year_class_id == year_class_id,
            row.kind == kind,
            row.period_id == period_id,
            row.student_id.in_(student_ids),
        )
    ).all()
    grades: dict[UUID, dict[UUID, str]] = defaultdict(dict)
    given = select(AreaGrade).where(AreaGrade.assessment_id.in_([r.id for r in rows]))
    for grade in ctx.db.scalars(given):
        grades[grade.assessment_id][grade.area_id] = grade.grade
    return {r.student_id: (r, grades[r.id]) for r in rows}


def students_of(
    ctx: Context, section: SectionInfo, period: Period, shown: Listing
) -> dict[UUID, int | None]:
    """Whom a publication covers, with their roll numbers (research R5)."""
    found = {
        x.student_id: x.roll_number
        for x in students.stays(ctx, [section.id], period.last_day, period.last_day)
    }
    if period.kind == "exam":  # with those who were added to the exam
        placed = shown.placed[period.id]
        found |= {i: roll for i, (place, roll) in placed.items() if place == section.id}
    return found


def work_out(ctx: Context, section: SectionInfo, kind: str, period_id: UUID) -> Result:
    """The results of everyone in a section who does not have this report card yet."""
    plan = plans.load(ctx, [section.year_class_id]).get(section.year_class_id)
    wanted = period(ctx, section, plan, kind, period_id)
    if plan is None or not wanted.exams:
        raise invalid("period_id", "no_exams")
    everywhere = academics.section_ids(ctx, section.year.id, section.class_id)
    shown = Listing(ctx, everywhere, wanted.exams)
    covered = students_of(ctx, section, wanted, shown)
    earlier = latest_cards(ctx, kind, period_id, student_ids=covered)
    people = students.named(ctx, section, covered.keys() - earlier.keys())

    kept = _rules(ctx, plan, wanted, shown.names)
    keys: set[Key] = set()
    for student_id in people:
        takes = shown.takes(section.year_class_id, student_id)
        applies = [e.id for e in wanted.exams if student_id in shown.placed[e.id]]
        kept["students"][str(student_id)] = {
            "takes": sorted(str(i) for i in takes),
            "applies": sorted(str(i) for i in applies),
        }
        keys |= {
            (e, shown.placed[e][student_id][0], x)
            for e in applies
            for x in takes
            if plan.parts.get((e, x))
        }
    states = listing.states(ctx, shown, {section.year_class_id: plan}, sorted(keys))
    open_ = {k: state for k, state in states.items() if not state.done}
    exams = {e.id: e for e in wanted.exams}
    result = Result(
        wanted,
        kept,
        {},
        {},
        missing=listing.summaries(ctx, shown, exams, open_),
        published=len(earlier),
    )
    marks = marks_of(ctx, exams, people)
    calculated = {i: recalculate(kept, i, marks[i]) for i in people}
    _complete(ctx, section, result, calculated, people, covered)
    _rank(result, earlier)
    return result


def recalculate(kept: Mapping[str, Any], student_id: UUID, marks: rules.Marks) -> dict[str, Any]:
    """One student's figures by the rules of a publication (FR-021)."""
    own = kept["students"][str(student_id)]
    return rules.calculate(kept, marks, set(own["takes"]), set(own["applies"]))  # type: ignore[arg-type]


def _complete(
    ctx: Context,
    section: SectionInfo,
    result: Result,
    calculated: Mapping[UUID, dict[str, Any]],
    people: Mapping[UUID, students.Person],
    rolls: Mapping[UUID, int | None],
) -> None:
    """Add names, attendance, areas and remarks, and what a person should look at."""
    wanted, kept = result.period, result.rules
    until = min(academics.today(ctx), wanted.last_day)
    present = attendance.totals(ctx, section.year, people, until) if people else {}
    given = assessments(ctx, section.year_class_id, wanted.kind, wanted.id, people)
    settings = setup.settings(ctx, section.school_id)
    hierarchy = ctx.grants.hierarchy
    head = {
        "school_name": hierarchy.school_names[section.school_id],
        "campus_name": organizations.campus_names(ctx.db, [section.campus_id])[section.campus_id],
        "year_name": section.year.name,
        "period_name": wanted.name,
        "class_name": section.class_name,
        "section_name": section.name,
    }
    shares: dict[str, list[float]] = defaultdict(list)
    for content in calculated.values():
        for subject in content["subjects"]:
            if subject["percent"] is not None:
                shares[subject["class_subject_id"]].append(subject["percent"])
    average = {k: sum(v) / len(v) for k, v in shares.items()}
    for student_id, content in calculated.items():
        assessment, grades = given.get(student_id, (None, {}))
        days = present.get(student_id)
        areas = [
            {"area_id": a["id"], "name": a["name"], "grade": grades.get(UUID(a["id"]))}
            for a in kept["areas"]
        ]
        remark = assessment.remark if assessment else None
        notices = rules.notices(content, average)
        no_area = any(a["grade"] is None for a in areas)
        notices += ["area_missing"] * no_area + ["remark_missing"] * (remark is None)
        result.required_missing += settings.areas_required and no_area
        result.required_missing += settings.remarks_required and remark is None
        result.notices[student_id] = notices
        result.contents[student_id] = {
            **head,
            "full_name": people[student_id].name,
            "admission_number": people[student_id].number,
            "roll_number": rolls[student_id],
            **content,
            "rank": None,
            "attendance": {**days, "until": str(until)} if days else None,
            "areas": areas,
            "remark": remark,
        }


def _rank(result: Result, earlier: Mapping[UUID, ReportCard]) -> None:
    if not result.rules["ranks"]:
        return
    found = rules.ranks(
        {
            **{i: c.content["percent"] for i, c in earlier.items()},
            **{i: c["percent"] for i, c in result.contents.items()},
        }
    )
    for student_id, content in result.contents.items():
        content["rank"] = found[student_id]
