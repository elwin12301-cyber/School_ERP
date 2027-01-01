"""Answers the questions that academic setup asks before it changes."""

from datetime import date
from uuid import UUID

from sqlalchemy import delete, func, select

from erp.core.errors import conflict
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.exams.models import (
    AssessmentPlan,
    Exam,
    ExamMark,
    ExamPaper,
    ExamPapers,
    ExamPart,
    ExtraExamStudent,
    PlanArea,
    PlanExam,
    PlanSubject,
)


class ExamAnswers:
    def students_using(self, ctx: Context, kind: str, item_id: UUID) -> int:
        """Students with marks in a subject. Marks belong to the class subject for good."""
        if kind != "class_subject":
            return 0
        query = select(func.count(ExamMark.student_id.distinct()))
        return ctx.db.scalar(query.where(ExamMark.class_subject_id == item_id)) or 0

    def undecided(self, ctx: Context, closing: UUID, following: UUID, last_day: date) -> int:
        return 0

    def dates_changed(self, ctx: Context, year_id: UUID, old: tuple[date, date]) -> None:
        """Exams must stay inside the year, and inside their term."""
        year = academics.find_year(ctx, year_id)
        query = select(func.min(Exam.starts_on), func.max(Exam.ends_on))
        first, last = ctx.db.execute(query.where(Exam.year_id == year_id)).one()
        if first and (first < year.starts_on or last > year.ends_on):
            raise conflict("in_use")
        terms = {t.id: t for t in academics.terms_of(ctx, year_id)}
        inside = select(Exam).where(Exam.year_id == year_id, Exam.term_id.is_not(None))
        for exam in ctx.db.scalars(inside):
            term = terms[exam.term_id] if exam.term_id else year
            if exam.starts_on < term.starts_on or exam.ends_on > term.ends_on:
                raise conflict("in_use")

    def became_current(self, ctx: Context, year_id: UUID) -> None:
        """Results of an earlier year stay as they are."""

    def year_deleted(self, ctx: Context, year_id: UUID) -> None:
        """Marks and results keep a year from being deleted, by their references."""
        classes = [c.id for c in academics.year_classes(ctx, year_id)]
        exams = select(Exam.id).where(Exam.year_id == year_id)
        ctx.db.execute(delete(ExtraExamStudent).where(ExtraExamStudent.exam_id.in_(exams)))
        for table in (
            ExamPaper,
            ExamPapers,
            ExamPart,
            PlanArea,
            PlanExam,
            PlanSubject,
            AssessmentPlan,
        ):
            ctx.db.execute(delete(table).where(table.year_class_id.in_(classes)))
        ctx.db.execute(delete(Exam).where(Exam.year_id == year_id))


academics.register(ExamAnswers())
