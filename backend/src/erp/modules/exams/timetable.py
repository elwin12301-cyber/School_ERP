"""Dates and times of papers (Story 7, FR-028)."""

from collections import defaultdict
from collections.abc import Iterable
from itertools import combinations
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import delete, select

from erp.core.errors import conflict, invalid
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import ClassInfo, SubjectInfo
from erp.modules.attendance import public as attendance
from erp.modules.exams import plans, reach, setup
from erp.modules.exams import schemas as s
from erp.modules.exams.listing import Listing
from erp.modules.exams.models import Exam, ExamPaper, ExamPapers
from erp.modules.exams.rules import overlap


def _described(ctx: Context, exam: Exam, classes: Iterable[ClassInfo]) -> list[dict[str, Any]]:
    year = academics.find_year(ctx, exam.year_id)
    papers: dict[UUID, list[ExamPaper]] = defaultdict(list)
    query = select(ExamPaper).where(ExamPaper.exam_id == exam.id)
    for row in ctx.db.scalars(query.order_by(ExamPaper.on, ExamPaper.starts_at, ExamPaper.id)):
        papers[row.year_class_id].append(row)
    versions = {
        r.year_class_id: r.version
        for r in ctx.db.scalars(select(ExamPapers).where(ExamPapers.exam_id == exam.id))
    }
    campuses: dict[UUID, set[UUID]] = defaultdict(set)
    for section in academics.section_ids(ctx, exam.year_id).values():
        campuses[section.year_class_id].add(section.campus_id)
    names = ("class_subject_id", "on", "starts_at", "ends_at", "title", "room")
    result = []
    for item in classes:
        own = papers[item.id]
        off = attendance.days_off(
            ctx, year, campuses[item.id], {(item.class_id, p.on) for p in own}
        )
        result.append(
            {
                "class_id": item.class_id,
                "class_name": item.name,
                "papers": [{n: getattr(p, n) for n in names} for p in own],
                "days_off": sorted(on for _, on in off),
                "version": versions.get(item.id, 0),
            }
        )
    return result


def view(ctx: Context, exam_id: UUID) -> Any:
    exam = setup.find_exam(ctx, exam_id)
    reach.view_school(ctx, exam.school_id)
    classes = academics.year_classes(ctx, exam.year_id)
    return {
        "exam_id": exam_id,
        "exam_name": exam.name,
        "classes": _described(ctx, exam, classes),
    }


def save(ctx: Context, exam_id: UUID, class_id: UUID, body: s.PapersSave) -> Any:
    exam = setup.find_exam(ctx, exam_id)
    reach.change_school(ctx, exam.school_id, "exam.schedule")
    year = academics.change_year(ctx, exam.year_id)
    exam = setup.find_exam(ctx, exam_id)
    item = plans.class_in_year(ctx, exam.year_id, class_id)
    query = select(ExamPapers).where(
        ExamPapers.exam_id == exam_id, ExamPapers.year_class_id == item.id
    )
    row = ctx.db.scalars(query).one_or_none()
    if (row.version if row else 0) != body.version:
        raise conflict("changed")
    _check(ctx, exam, item, body.papers)
    common = {
        "organization_id": ctx.organization.id,
        "exam_id": exam_id,
        "year_class_id": item.id,
    }
    if row is None:
        ctx.db.add(ExamPapers(**common, version=1))
    else:
        row.version += 1
    ctx.db.flush()
    ctx.db.execute(
        delete(ExamPaper).where(ExamPaper.exam_id == exam_id, ExamPaper.year_class_id == item.id)
    )
    ctx.db.add_all(ExamPaper(id=uuid7(), **common, **p.model_dump()) for p in body.papers)
    ctx.db.flush()
    new = {"exam": exam.name, "class": item.name, "papers": len(body.papers)}
    setup.record(ctx, "exam_timetable.updated", "exam", exam_id, year.school_id, None, new)
    return _described(ctx, exam, [item])[0]


def _check(ctx: Context, exam: Exam, item: ClassInfo, papers: list[s.Paper]) -> None:
    subjects = {x.id: x for x in academics.class_subjects(ctx, [item.id])}
    for p in papers:
        if p.class_subject_id not in subjects:
            raise invalid("papers", "unknown_subject")
        if not exam.starts_on <= p.on <= exam.ends_on:
            raise invalid("papers", "outside_dates")
        if p.ends_at <= p.starts_at:
            raise invalid("papers", "before_start")
    together = [
        (subjects[a.class_subject_id], subjects[b.class_subject_id])
        for a, b in combinations(papers, 2)
        if a.on == b.on and overlap((a.starts_at, a.ends_at), (b.starts_at, b.ends_at))
    ]
    if not together:
        return
    sections = academics.section_ids(ctx, exam.year_id, item.class_id)
    taken: list[set[UUID]] | None = None
    for first, second in together:
        clash = first.id == second.id or (first.compulsory and second.compulsory)
        if not clash:
            if taken is None:
                shown = Listing(ctx, sections, [exam])
                taken = [shown.takes(item.id, i) for i in shown.placed[exam.id]]
            clash = any({first.id, second.id} <= own for own in taken)
        if clash:
            raise conflict("papers_overlap", item=_pair(first, second))


def _pair(first: SubjectInfo, second: SubjectInfo) -> str:
    return first.name if first.id == second.id else f"{first.name}, {second.name}"
