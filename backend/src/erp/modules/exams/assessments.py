"""Grades of areas without marks, and remarks (Story 6, FR-012)."""

from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import delete, select

from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import SectionInfo
from erp.modules.access import public as access
from erp.modules.exams import calculation, plans, publishing, reach, setup
from erp.modules.exams import schemas as s
from erp.modules.exams.calculation import Period
from erp.modules.exams.listing import Listing
from erp.modules.exams.models import AreaGrade, CoScholasticArea, StudentAssessment
from erp.modules.exams.plans import ClassPlan
from erp.modules.students import public as students


def _enters(ctx: Context, section: SectionInfo) -> bool:
    return reach.may(ctx, "mark.enter", section) and (
        reach.may(ctx, "mark.enter_all", section) or section.id in reach.own(ctx).sections
    )


def _find(
    ctx: Context, section_id: UUID, kind: str, period_id: UUID
) -> tuple[SectionInfo, ClassPlan, Period, dict[UUID, int | None]]:
    section = reach.find(ctx, section_id)
    if not reach.may(ctx, "result.view", section) or not (
        reach.may(ctx, "result.view_all", section) or _enters(ctx, section)
    ):
        raise not_found()
    plan = plans.load(ctx, [section.year_class_id]).get(section.year_class_id)
    period = calculation.period(ctx, section, plan, kind, period_id)
    if plan is None:
        raise not_found()
    shown = Listing(ctx, {section_id: section}, period.exams)
    return section, plan, period, calculation.students_of(ctx, section, period, shown)


def view(ctx: Context, section_id: UUID, kind: str, period_id: UUID) -> Any:
    section, plan, _, covered = _find(ctx, section_id, kind, period_id)
    people = students.named(ctx, section, covered)
    found = calculation.assessments(ctx, section.year_class_id, kind, period_id, people)
    areas = {
        a.id: a
        for a in ctx.db.scalars(
            select(CoScholasticArea).where(CoScholasticArea.id.in_(plan.area_ids))
        )
    }
    scale = plan.row.area_scale_id
    cards = calculation.latest_cards(ctx, kind, period_id, student_ids=covered)
    rows = []
    for person in people.values():
        row, grades = found.get(person.id, (None, {}))
        rows.append(
            {
                "student_id": person.id,
                "full_name": person.name,
                "roll_number": covered[person.id],
                "grades": [{"area_id": i, "grade": grades.get(i)} for i in plan.area_ids],
                "remark": row.remark if row else None,
                "version": row.version if row else 0,
            }
        )
    return {
        "section_id": section_id,
        "kind": kind,
        "period_id": period_id,
        "areas": [areas[i] for i in plan.area_ids],
        "grades": [b.grade for b in setup.bands(ctx, [scale])[scale]] if scale else [],
        "students": sorted(rows, key=lambda r: r["roll_number"] or 10_000),
        "published": bool(covered) and covered.keys() <= cards.keys(),
    }


def save(ctx: Context, section_id: UUID, body: s.AssessmentsSave) -> Any:
    section, *_ = _find(ctx, section_id, body.kind, body.period_id)
    if not _enters(ctx, section):
        raise access.denied("mark.enter", access.campus(section.school_id, section.campus_id))
    academics.change_section(ctx, section_id, "mark.enter", shared=True)
    section, plan, period, covered = _find(ctx, section_id, body.kind, body.period_id)
    ids = [x.student_id for x in body.students]
    if len(set(ids)) != len(ids) or not set(ids) <= students.named(ctx, section, covered).keys():
        raise invalid("students", "unknown")
    if calculation.latest_cards(ctx, body.kind, body.period_id, student_ids=ids):
        raise conflict("result_published")
    scale = plan.row.area_scale_id
    allowed = {b.grade for b in setup.bands(ctx, [scale])[scale]} if scale else set()
    students.lock(ctx, ids)
    found = calculation.assessments(ctx, section.year_class_id, body.kind, body.period_id, ids)
    for sent in body.students:
        for given in sent.grades or ():
            if given.area_id not in plan.area_ids:
                raise invalid("grades", "unknown_area")
            if given.grade is not None and given.grade not in allowed:
                raise invalid("grades", "unknown_grade")
        row, grades = found.get(sent.student_id, (None, {}))
        if (row.version if row else 0) != sent.version:
            raise conflict("changed")
        if row is None:
            row = StudentAssessment(
                id=uuid7(),
                organization_id=ctx.organization.id,
                student_id=sent.student_id,
                year_class_id=section.year_class_id,
                kind=body.kind,
                period_id=body.period_id,
                version=0,
            )
            ctx.db.add(row)
        if "remark" in sent.model_fields_set:
            row.remark = sent.remark
        row.version += 1
        ctx.db.flush()
        wanted = {**grades, **{g.area_id: g.grade for g in sent.grades or ()}}
        write_grades(ctx, section.school_id, row.id, wanted)
    new = {"period": period.name, "students": len(ids)}
    publishing.record(ctx, "assessment.saved", section, **new)
    return view(ctx, section_id, body.kind, body.period_id)


def write_grades(
    ctx: Context, school_id: UUID, assessment_id: UUID, wanted: dict[UUID, str | None]
) -> None:
    ctx.db.execute(delete(AreaGrade).where(AreaGrade.assessment_id == assessment_id))
    ctx.db.expire_all()
    ctx.db.add_all(
        AreaGrade(
            organization_id=ctx.organization.id,
            assessment_id=assessment_id,
            area_id=area_id,
            school_id=school_id,
            grade=grade,
        )
        for area_id, grade in wanted.items()
        if grade is not None
    )
    ctx.db.flush()
