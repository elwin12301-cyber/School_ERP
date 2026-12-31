"""Answers the questions that academic setup asks before it changes (research R5)."""

from datetime import date
from uuid import UUID

from sqlalchemy import and_, func, or_, select

from erp.core.errors import conflict
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.students import places
from erp.modules.students.models import Admission, ChosenSubject, Enrolment, SubjectChoice


class StudentAnswers:
    def students_using(self, ctx: Context, kind: str, item_id: UUID) -> int:
        if kind == "section":  # now or later; the past does not stop a section from closing
            query = select(func.count(Enrolment.student_id.distinct())).where(
                Enrolment.section_id == item_id, Enrolment.ends_on >= academics.today(ctx)
            )
        elif kind == "combination":
            query = select(func.count()).where(SubjectChoice.combination_id == item_id)
        else:
            combined = academics.combinations_with(ctx, item_id)
            query = (
                select(func.count(SubjectChoice.student_id.distinct()))
                .select_from(SubjectChoice)
                .outerjoin(
                    ChosenSubject,
                    and_(
                        ChosenSubject.choice_id == SubjectChoice.id,
                        ChosenSubject.class_subject_id == item_id,
                    ),
                )
                .where(
                    or_(
                        ChosenSubject.choice_id.is_not(None),
                        SubjectChoice.combination_id.in_(combined),
                    )
                )
            )
        return ctx.db.scalar(query) or 0

    def undecided(self, ctx: Context, closing: UUID, following: UUID, last_day: date) -> int:
        return len(places.undecided(ctx, closing, following, last_day))

    def dates_changed(self, ctx: Context, year_id: UUID, old: tuple[date, date]) -> None:
        """Places that began or ended with the year move with it. Others must still fit."""
        year = academics.find_year(ctx, year_id)
        rows = ctx.db.execute(
            select(Enrolment, Admission.joined_on, Admission.last_day)
            .join(Admission, Admission.id == Enrolment.admission_id)
            .where(Enrolment.year_id == year_id)
        ).all()
        for row, joined_on, last_day in rows:
            if row.starts_on == old[0]:
                row.starts_on = max(year.starts_on, joined_on)
            if row.ends_on == old[1]:
                row.ends_on = min(year.ends_on, last_day or year.ends_on)
            inside = year.starts_on <= row.starts_on <= row.ends_on <= year.ends_on
            if not inside:
                raise conflict("in_use")
        ctx.db.flush()

    def became_current(self, ctx: Context, year_id: UUID) -> None:
        """Students promoted to another campus now belong there (research R13)."""
        sections = academics.section_ids(ctx, year_id)
        rows = ctx.db.execute(
            select(Admission, Enrolment.section_id)
            .join(Enrolment, Enrolment.admission_id == Admission.id)
            .where(Enrolment.year_id == year_id, Admission.latest)
            .order_by(Enrolment.starts_on.desc())
        ).all()
        for admission, section_id in rows:  # the first place of the year decides
            if admission.campus_id != sections[section_id].campus_id:
                admission.campus_id = sections[section_id].campus_id
                admission.version += 1
        ctx.db.flush()

    def year_deleted(self, ctx: Context, year_id: UUID) -> None:
        """Places in a year stop its deletion, by the references of the database."""


academics.register(StudentAnswers())
