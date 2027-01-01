"""Who is marked in which exam, section and subject (FR-009, research R5).

The place on the last day of an exam decides, so a list does not change when students move later.
"""

from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import func, select

from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import SectionInfo
from erp.modules.exams.models import Exam, ExamMark, ExtraExamStudent, MarkSheet
from erp.modules.exams.plans import ClassPlan
from erp.modules.students import public as students

Key = tuple[UUID, UUID, UUID]  # exam, section and subject


class Listing:
    """Students of some sections in some exams. Moves inside a class need all its sections."""

    def __init__(
        self, ctx: Context, sections: Mapping[UUID, SectionInfo], exams: Collection[Exam]
    ) -> None:
        self.sections = sections
        # Section and roll number of each student, by exam.
        self.placed: dict[UUID, dict[UUID, tuple[UUID, int | None]]] = {e.id: {} for e in exams}
        self.rolls: dict[tuple[UUID, UUID], int | None] = {}
        if exams:
            first, last = min(e.ends_on for e in exams), max(e.ends_on for e in exams)
            for stay in students.stays(ctx, sections, first, last):
                self.rolls[(stay.section_id, stay.student_id)] = stay.roll_number
                for exam in exams:
                    if stay.covers(exam.ends_on):
                        self.placed[exam.id][stay.student_id] = (stay.section_id, stay.roll_number)
        extra = ExtraExamStudent
        added = select(extra).where(extra.exam_id.in_(self.placed), extra.section_id.in_(sections))
        for row in ctx.db.scalars(added):
            roll = self.rolls.get((row.section_id, row.student_id))
            self.placed[row.exam_id][row.student_id] = (row.section_id, roll)

        self.classes = {s.year_class_id for s in sections.values()}
        everyone = {i for found in self.placed.values() for i in found}
        self.chosen = students.chosen_subjects(ctx, self.classes, everyone)
        self.compulsory: dict[UUID, set[UUID]] = defaultdict(set)
        self.names: dict[UUID, str] = {}
        for subject in academics.class_subjects(ctx, self.classes):
            self.names[subject.id] = subject.name
            if subject.compulsory:
                self.compulsory[subject.year_class_id].add(subject.id)

    def takes(self, year_class_id: UUID, student_id: UUID) -> set[UUID]:
        return self.compulsory[year_class_id] | self.chosen.get((year_class_id, student_id), set())

    def students(self, key: Key) -> dict[UUID, int | None]:
        """Who is on one mark sheet, with their roll numbers."""
        exam_id, section_id, subject_id = key
        year_class_id = self.sections[section_id].year_class_id
        common = subject_id in self.compulsory[year_class_id]
        return {
            student_id: roll
            for student_id, (place, roll) in self.placed[exam_id].items()
            if place == section_id
            and (common or subject_id in self.chosen.get((year_class_id, student_id), ()))
        }


@dataclass(frozen=True)
class State:
    """How far one mark sheet is."""

    row: MarkSheet | None
    listed: dict[UUID, int | None]
    complete: set[UUID]

    @property
    def done(self) -> bool:
        return (
            self.row is not None
            and self.row.status == "submitted"
            and self.listed.keys() <= self.complete
        )


def required(plans: Mapping[UUID, ClassPlan], sections: Iterable[SectionInfo]) -> list[Key]:
    """Every sheet that the plans ask for."""
    return [
        (exam_id, section.id, subject.class_subject_id)
        for section in sections
        if (plan := plans.get(section.year_class_id))
        for exam_id in plan.weights
        for subject in plan.subjects
        if plan.parts.get((exam_id, subject.class_subject_id))
    ]


def states(
    ctx: Context, listing: Listing, plans: Mapping[UUID, ClassPlan], keys: Collection[Key]
) -> dict[Key, State]:
    exam_ids = {k[0] for k in keys}
    rows = {
        (r.exam_id, r.section_id, r.class_subject_id): r
        for r in ctx.db.scalars(
            select(MarkSheet).where(
                MarkSheet.exam_id.in_(exam_ids), MarkSheet.section_id.in_({k[1] for k in keys})
            )
        )
    }
    mark = ExamMark
    entered = ctx.db.execute(
        select(mark.exam_id, mark.class_subject_id, mark.student_id, func.count())
        .where(
            mark.exam_id.in_(exam_ids),
            mark.class_subject_id.in_({k[2] for k in keys}),
            mark.state != "empty",
        )
        .group_by(mark.exam_id, mark.class_subject_id, mark.student_id)
    )
    parts = {
        key: len(found) for plan in plans.values() for key, found in plan.parts.items() if found
    }
    complete: dict[tuple[UUID, UUID], set[UUID]] = defaultdict(set)
    for exam_id, subject_id, student_id, count in entered:
        if count >= parts.get((exam_id, subject_id), 0):
            complete[(exam_id, subject_id)].add(student_id)
    return {
        key: State(rows.get(key), listing.students(key), complete[(key[0], key[2])]) for key in keys
    }


def summaries(
    ctx: Context, listing: Listing, exams: Mapping[UUID, Exam], found: Mapping[Key, State]
) -> list[dict[str, Any]]:
    """The sheets as lists show them. Sheets without students are left out."""
    teachers = academics.subject_teachers(ctx, {k[1] for k in found}, academics.today(ctx))
    result = []
    for (exam_id, section_id, subject_id), state in found.items():
        if not state.listed:
            continue
        section, row = listing.sections[section_id], state.row
        result.append(
            {
                "exam_id": exam_id,
                "exam_name": exams[exam_id].name,
                "section_id": section_id,
                "class_name": section.class_name,
                "section_name": section.name,
                "class_subject_id": subject_id,
                "subject_name": listing.names[subject_id],
                "status": row.status if row else "not_started",
                "entered": len(state.listed.keys() & state.complete),
                "students": len(state.listed),
                "teacher": teachers.get((section_id, subject_id)),
                "submitted_at": row.submitted_at if row and row.status == "submitted" else None,
                "returned": bool(row and row.status == "in_progress" and row.return_note),
            }
        )
    return result
