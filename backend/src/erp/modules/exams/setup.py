"""Settings, grading scales, co-scholastic areas and exams (Story 1)."""

from collections import defaultdict
from collections.abc import Collection
from datetime import date
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import delete, func, or_, select

from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import YearInfo
from erp.modules.audit.public import Event, changes
from erp.modules.exams import reach
from erp.modules.exams import schemas as s
from erp.modules.exams.models import (
    AreaGrade,
    AssessmentPlan,
    CoScholasticArea,
    Exam,
    ExamPaper,
    ExamPapers,
    ExamPart,
    ExamSettings,
    ExtraExamStudent,
    GradeBand,
    GradingScale,
    MarkSheet,
    PlanExam,
    Publication,
    StudentAssessment,
)

CARD = {
    "marks": True,
    "grades": True,
    "attendance": True,
    "areas": True,
    "remarks": True,
    "ranks": False,
}


def record(
    ctx: Context, action: str, target: str, id_: UUID, school_id: UUID, old: Any, new: Any
) -> None:
    ctx.record(Event(action, "success", target, id_, school_id, old=old, new=new))


def check_version(row: Any, version: int) -> None:
    if row.version != version:
        raise conflict("changed")
    row.version += 1


# Settings


def settings(ctx: Context, school_id: UUID) -> ExamSettings:
    """The school's settings. Until the first change they are the usual ones, with version 0."""
    query = select(ExamSettings).where(ExamSettings.school_id == school_id)
    return ctx.db.scalars(query).one_or_none() or ExamSettings(
        school_id=school_id,
        organization_id=ctx.organization.id,
        card=CARD,
        ranks=False,
        areas_required=False,
        remarks_required=False,
        version=0,
    )


def view_settings(ctx: Context, school_id: UUID) -> Any:
    reach.view_school(ctx, school_id)
    return settings(ctx, school_id)


def update_settings(ctx: Context, school_id: UUID, body: s.ExamSettingsUpdate) -> Any:
    reach.change_school(ctx, school_id)
    row = settings(ctx, school_id)
    fields = ("card", "ranks", "areas_required", "remarks_required")
    before = {f: getattr(row, f) for f in fields}
    check_version(row, body.version)
    for key, value in s.given(body).items():
        setattr(row, key, value)
    ctx.db.add(row)
    ctx.db.flush()
    old, new = changes(before, {f: getattr(row, f) for f in fields})
    if new:
        for shown in (old, new):
            if "card" in shown:
                shown["card"] = sorted(k for k, v in shown["card"].items() if v)
        record(ctx, "exam_settings.updated", "school", school_id, school_id, old, new)
    return row


# Grading scales


def bands(ctx: Context, scale_ids: Collection[UUID]) -> dict[UUID, list[GradeBand]]:
    """Highest first."""
    found: dict[UUID, list[GradeBand]] = defaultdict(list)
    query = select(GradeBand).where(GradeBand.scale_id.in_(scale_ids))
    for row in ctx.db.scalars(query.order_by(GradeBand.scale_id, GradeBand.position)):
        found[row.scale_id].append(row)
    return found


def _scales(ctx: Context, rows: Collection[GradingScale]) -> list[dict[str, Any]]:
    found = bands(ctx, [r.id for r in rows])
    result = []
    for r in rows:
        used = select(Publication.id).where(Publication.scale_ids.contains([r.id])).limit(1)
        result.append(
            {
                "id": r.id,
                "school_id": r.school_id,
                "name": r.name,
                "kind": r.kind,
                "bands": [
                    {
                        "grade": b.grade,
                        "from_percent": b.from_percent,
                        "description": b.description,
                    }
                    for b in found[r.id]
                ],
                "status": r.status,
                "in_use": ctx.db.scalar(used) is not None,
                "version": r.version,
            }
        )
    return result


def scales(ctx: Context, school_id: UUID) -> Any:
    reach.view_school(ctx, school_id)
    query = select(GradingScale).where(GradingScale.school_id == school_id)
    return _scales(ctx, ctx.db.scalars(query.order_by(GradingScale.kind, GradingScale.name)).all())


def _ordered(kind: str, wanted: list[s.Band]) -> list[s.Band]:
    """Each grade reaches up to the next one, so only the start can be wrong (research R4)."""
    names = [b.grade.casefold() for b in wanted]
    if len(set(names)) != len(names):
        raise invalid("bands", "same_name")
    if kind == "co_scholastic":
        return wanted
    starts = [b.from_percent for b in wanted]
    if len(set(starts)) != len(starts):
        raise invalid("bands", "overlap")
    if min(starts) != 0:
        raise invalid("bands", "must_start_at_zero")
    return sorted(wanted, key=lambda b: -b.from_percent)


def _write_bands(ctx: Context, scale: GradingScale, wanted: list[s.Band]) -> None:
    ctx.db.execute(delete(GradeBand).where(GradeBand.scale_id == scale.id))
    ctx.db.expire_all()
    for position, band in enumerate(_ordered(scale.kind, wanted)):
        ctx.db.add(
            GradeBand(
                organization_id=ctx.organization.id,
                scale_id=scale.id,
                school_id=scale.school_id,
                position=position,
                grade=band.grade,
                from_percent=band.from_percent,
                description=band.description,
            )
        )
    ctx.db.flush()


def _grades(wanted: Collection[Any]) -> list[str]:
    return [f"{b.grade} {b.from_percent}" for b in wanted]


def add_scale(ctx: Context, school_id: UUID, body: s.GradingScaleCreate) -> Any:
    reach.change_school(ctx, school_id)
    row = GradingScale(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=school_id,
        name=body.name,
        kind=body.kind,
        status="active",
        version=1,
    )
    ctx.db.add(row)
    ctx.db.flush()
    _write_bands(ctx, row, body.bands)
    new = {"name": row.name, "kind": row.kind, "grades": _grades(body.bands)}
    record(ctx, "grading_scale.created", "grading_scale", row.id, school_id, None, new)
    return _scales(ctx, [row])[0]


def _find(ctx: Context, table: Any, id_: UUID) -> Any:
    query = select(table).where(table.id == id_)
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    reach.change_school(ctx, row.school_id)
    return ctx.db.scalars(query).one()


def update_scale(ctx: Context, grading_scale_id: UUID, body: s.GradingScaleUpdate) -> Any:
    row = _find(ctx, GradingScale, grading_scale_id)
    check_version(row, body.version)
    known = bands(ctx, [row.id])[row.id]
    before = {"name": row.name, "status": row.status, "grades": _grades(known)}
    if body.bands is not None:
        wanted = _ordered(row.kind, body.bands)
        if _grades(wanted) != before["grades"]:
            _may_change_bands(ctx, row, {b.grade for b in known} - {b.grade for b in wanted})
        _write_bands(ctx, row, wanted)
    row.name, row.status = body.name or row.name, body.status or row.status
    ctx.db.flush()
    after = {
        "name": row.name,
        "status": row.status,
        "grades": _grades(bands(ctx, [row.id])[row.id]),
    }
    old, new = changes(before, after)
    if new:
        record(ctx, "grading_scale.updated", "grading_scale", row.id, row.school_id, old, new)
    return _scales(ctx, [row])[0]


def _may_change_bands(ctx: Context, row: GradingScale, removed: set[str]) -> None:
    if _scales(ctx, [row])[0]["in_use"]:
        raise conflict("result_published")
    given = (
        select(AreaGrade.area_id)
        .join(StudentAssessment, StudentAssessment.id == AreaGrade.assessment_id)
        .join(AssessmentPlan, AssessmentPlan.year_class_id == StudentAssessment.year_class_id)
        .where(AssessmentPlan.area_scale_id == row.id, AreaGrade.grade.in_(removed))
    )
    if removed and ctx.db.scalar(given.limit(1)):
        raise conflict("in_use")


# Areas graded without marks


def areas(ctx: Context, school_id: UUID) -> Any:
    reach.view_school(ctx, school_id)
    query = select(CoScholasticArea).where(CoScholasticArea.school_id == school_id)
    return ctx.db.scalars(query.order_by(CoScholasticArea.name)).all()


def add_area(ctx: Context, school_id: UUID, body: s.AreaCreate) -> Any:
    reach.change_school(ctx, school_id)
    row = CoScholasticArea(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=school_id,
        name=body.name,
        status="active",
        version=1,
    )
    ctx.db.add(row)
    ctx.db.flush()
    new = {"name": row.name}
    record(ctx, "co_scholastic_area.created", "co_scholastic_area", row.id, school_id, None, new)
    return row


def update_area(ctx: Context, area_id: UUID, body: s.AreaUpdate) -> Any:
    row = _find(ctx, CoScholasticArea, area_id)
    check_version(row, body.version)
    before = {"name": row.name, "status": row.status}
    row.name, row.status = body.name or row.name, body.status or row.status
    ctx.db.flush()
    old, new = changes(before, {"name": row.name, "status": row.status})
    if new:
        action = "co_scholastic_area.updated"
        record(ctx, action, "co_scholastic_area", row.id, row.school_id, old, new)
    return row


# Exams


def exams_of(ctx: Context, year_id: UUID) -> list[Exam]:
    query = select(Exam).where(Exam.year_id == year_id)
    return list(ctx.db.scalars(query.order_by(Exam.position, Exam.starts_on, Exam.name)))


def find_exam(ctx: Context, exam_id: UUID) -> Exam:
    """Any exam of the organization. The caller decides whether the person may see it."""
    row = ctx.db.scalars(select(Exam).where(Exam.id == exam_id)).one_or_none()
    if row is None:
        raise not_found()
    return row


def _described(ctx: Context, rows: Collection[Exam]) -> list[dict[str, Any]]:
    pub = Publication
    query = select(pub.exam_id, func.count(pub.section_id.distinct())).group_by(pub.exam_id)
    published = {
        id_: count
        for id_, count in ctx.db.execute(query.where(pub.exam_id.in_([r.id for r in rows])))
    }
    names = ("id", "year_id", "name", "term_id", "starts_on", "ends_on", "position", "version")
    return [
        {**{n: getattr(r, n) for n in names}, "published_sections": published.get(r.id, 0)}
        for r in rows
    ]


def exams(ctx: Context, year_id: UUID) -> Any:
    year = academics.find_year(ctx, year_id)
    reach.view_school(ctx, year.school_id)
    return _described(ctx, exams_of(ctx, year_id))


def _open(ctx: Context, year_id: UUID) -> YearInfo:
    year = academics.find_year(ctx, year_id)
    reach.change_school(ctx, year.school_id)
    return academics.change_year(ctx, year_id)


def _check(
    ctx: Context, year: YearInfo, term_id: UUID | None, starts_on: date, ends_on: date
) -> str | None:
    """The name of the term, if the dates are possible."""
    if ends_on < starts_on:
        raise invalid("ends_on", "before_start")
    if starts_on < year.starts_on or ends_on > year.ends_on:
        raise invalid("starts_on", "outside_dates")
    if term_id is None:
        return None
    term = next((t for t in academics.terms_of(ctx, year.id) if t.id == term_id), None)
    if term is None:
        raise invalid("term_id", "unknown")
    if starts_on < term.starts_on or ends_on > term.ends_on:
        raise invalid("term_id", "outside_dates")
    return term.name


def add_exam(ctx: Context, year_id: UUID, body: s.ExamCreate) -> Any:
    year = _open(ctx, year_id)
    _check(ctx, year, body.term_id, body.starts_on, body.ends_on)
    last = ctx.db.scalar(select(func.max(Exam.position)).where(Exam.year_id == year_id))
    row = Exam(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=year.school_id,
        year_id=year_id,
        term_id=body.term_id,
        name=body.name,
        starts_on=body.starts_on,
        ends_on=body.ends_on,
        position=(last or 0) + 1,
        version=1,
    )
    ctx.db.add(row)
    ctx.db.flush()
    new = {"year": year.name, "name": row.name, "starts_on": row.starts_on, "ends_on": row.ends_on}
    record(ctx, "exam.created", "exam", row.id, year.school_id, None, new)
    return _described(ctx, [row])[0]


def _values(ctx: Context, row: Exam) -> dict[str, Any]:
    terms = {t.id: t.name for t in academics.terms_of(ctx, row.year_id)}
    return {
        "name": row.name,
        "starts_on": row.starts_on,
        "ends_on": row.ends_on,
        "term": terms.get(row.term_id) if row.term_id else None,
        "position": row.position,
    }


def update_exam(ctx: Context, exam_id: UUID, body: s.ExamUpdate) -> Any:
    year = _open(ctx, find_exam(ctx, exam_id).year_id)
    row = find_exam(ctx, exam_id)
    check_version(row, body.version)
    before = _values(ctx, row)
    wanted = s.given(body, "term_id")
    term_id = wanted.get("term_id", row.term_id)
    starts_on, ends_on = wanted.get("starts_on", row.starts_on), wanted.get("ends_on", row.ends_on)
    _check(ctx, year, term_id, starts_on, ends_on)
    if (term_id, starts_on, ends_on) != (row.term_id, row.starts_on, row.ends_on):
        _may_move(ctx, row, term_id)
        outside = select(ExamPaper.id).where(
            ExamPaper.exam_id == exam_id,
            or_(ExamPaper.on < starts_on, ExamPaper.on > ends_on),
        )
        if ctx.db.scalar(outside.limit(1)):
            raise invalid("starts_on", "papers_outside")
    for key, value in wanted.items():
        setattr(row, key, value)
    ctx.db.flush()
    old, new = changes(before, _values(ctx, row))
    if new:
        record(ctx, "exam.updated", "exam", row.id, row.school_id, old, {"year": year.name, **new})
    return _described(ctx, [row])[0]


def _may_move(ctx: Context, row: Exam, term_id: UUID | None) -> None:
    """The day decides who took the exam, and the term which results contain it."""
    pub = Publication
    used = select(pub.id).where(pub.exam_ids.contains([row.id]))
    # Also a published result of the term that the exam would join.
    joined = select(pub.id).where(
        pub.term_id == term_id,
        pub.year_class_id.in_(select(PlanExam.year_class_id).where(PlanExam.exam_id == row.id)),
    )
    if ctx.db.scalar(used.limit(1)) or (
        term_id not in (None, row.term_id) and ctx.db.scalar(joined.limit(1))
    ):
        raise conflict("result_published")


def delete_exam(ctx: Context, exam_id: UUID) -> None:
    year = _open(ctx, find_exam(ctx, exam_id).year_id)
    row = find_exam(ctx, exam_id)
    counted = select(PlanExam.exam_id).where(PlanExam.exam_id == exam_id, PlanExam.weight > 0)
    marked = select(MarkSheet.id).where(MarkSheet.exam_id == exam_id)
    graded = select(StudentAssessment.id).where(StudentAssessment.period_id == exam_id)
    if any(ctx.db.scalar(q.limit(1)) for q in (counted, marked, graded)):
        raise conflict("in_use")
    for table in (ExamPaper, ExamPapers, ExamPart, PlanExam, ExtraExamStudent):
        ctx.db.execute(delete(table).where(table.exam_id == exam_id))
    old = {"year": year.name, "name": row.name}
    ctx.db.delete(row)
    ctx.db.flush()
    record(ctx, "exam.deleted", "exam", exam_id, year.school_id, old, None)
