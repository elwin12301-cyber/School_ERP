"""Entering, submitting and returning marks (Story 2, FR-007 to FR-011, research R10)."""

from collections import defaultdict
from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal
from uuid import UUID, uuid7

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from erp.core import clock
from erp.core.errors import AppError, conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import SectionInfo
from erp.modules.access import public as access
from erp.modules.audit.public import Event
from erp.modules.exams import listing, plans, reach, setup
from erp.modules.exams import schemas as s
from erp.modules.exams.listing import Key, Listing, State
from erp.modules.exams.models import (
    Exam,
    ExamMark,
    ExamPart,
    ExtraExamStudent,
    MarkChange,
    MarkSheet,
    Publication,
    ReportCard,
)
from erp.modules.exams.plans import ClassPlan
from erp.modules.identity import public as identity
from erp.modules.students import public as students


@dataclass
class Sheet:
    exam: Exam
    section: SectionInfo
    subject_id: UUID
    plan: ClassPlan
    listing: Listing
    enters: bool

    @property
    def key(self) -> Key:
        return (self.exam.id, self.section.id, self.subject_id)

    @property
    def parts(self) -> list[ExamPart]:
        return self.plan.parts[(self.exam.id, self.subject_id)]

    @property
    def names(self) -> dict[str, Any]:
        """For the history."""
        return {
            "year": self.section.year.name,
            "class": self.section.class_name,
            "section": self.section.name,
            "exam": self.exam.name,
            "subject": self.listing.names[self.subject_id],
        }


def _find(ctx: Context, exam_id: UUID, section_id: UUID, subject_id: UUID) -> Sheet:
    exam, section = setup.find_exam(ctx, exam_id), reach.find(ctx, section_id)
    mine = reach.own(ctx)
    if not reach.sees_marks(ctx, section, subject_id, mine):
        raise not_found()
    plan = plans.load(ctx, [section.year_class_id]).get(section.year_class_id)
    if plan is None or not plan.parts.get((exam_id, subject_id)):
        raise not_found()
    found = Listing(ctx, {section_id: section}, [exam])
    enters = reach.enters(ctx, section, subject_id, mine)
    return Sheet(exam, section, subject_id, plan, found, enters)


def _state(ctx: Context, sheet: Sheet) -> State:
    plan = {sheet.section.year_class_id: sheet.plan}
    return listing.states(ctx, sheet.listing, plan, [sheet.key])[sheet.key]


def published_students(ctx: Context, exam_id: UUID, student_ids: Collection[UUID]) -> set[UUID]:
    """Students with a report card that contains the exam."""
    query = (
        select(ReportCard.student_id)
        .join(Publication, Publication.id == ReportCard.publication_id)
        .where(ReportCard.student_id.in_(student_ids), Publication.exam_ids.contains([exam_id]))
    )
    return set(ctx.db.scalars(query))


def _marks(
    ctx: Context, sheet: Sheet, student_ids: Collection[UUID]
) -> dict[UUID, dict[UUID, ExamMark]]:
    found: dict[UUID, dict[UUID, ExamMark]] = defaultdict(dict)
    query = select(ExamMark).where(
        ExamMark.exam_part_id.in_([p.id for p in sheet.parts]),
        ExamMark.student_id.in_(student_ids),
    )
    for row in ctx.db.scalars(query):
        found[row.student_id][row.exam_part_id] = row
    return found


def _described(ctx: Context, sheet: Sheet) -> dict[str, Any]:
    state = _state(ctx, sheet)
    people = students.named(ctx, sheet.section, state.listed)
    marks = _marks(ctx, sheet, people)
    row, listed = state.row, state.listed
    submitted = row is not None and row.status == "submitted"
    active = sheet.section.year.status in ("current", "reopened")
    finished = listed.keys() <= published_students(ctx, sheet.exam.id, listed)
    can: list[Literal["enter", "submit", "return"]] = []
    if active and not finished:
        if sheet.enters and not submitted:
            can += ["enter", "submit"]
        if submitted and reach.publisher(ctx, sheet.section):
            can.append("return")
    (summary,) = listing.summaries(
        ctx, sheet.listing, {sheet.exam.id: sheet.exam}, {sheet.key: state}
    ) or [_empty(sheet)]
    return {
        "summary": summary,
        "parts": sheet.parts,
        "students": sorted(
            (
                {
                    "student_id": person.id,
                    "full_name": person.name,
                    "roll_number": listed[person.id],
                    "marks": [
                        {"part_id": p.id, "state": m.state, "value": m.value}
                        if (m := marks[person.id].get(p.id))
                        else {"part_id": p.id, "state": "empty", "value": None}
                        for p in sheet.parts
                    ],
                    "version": sum(m.version for m in marks[person.id].values()),
                }
                for person in people.values()
            ),
            key=lambda r: r["roll_number"] or 10_000,
        ),
        "return_note": row.return_note if row else None,
        "can": can,
        "version": row.version if row else 0,
    }


def _empty(sheet: Sheet) -> dict[str, Any]:
    """A sheet on which nobody is listed."""
    return {
        "exam_id": sheet.exam.id,
        "exam_name": sheet.exam.name,
        "section_id": sheet.section.id,
        "class_name": sheet.section.class_name,
        "section_name": sheet.section.name,
        "class_subject_id": sheet.subject_id,
        "subject_name": sheet.listing.names[sheet.subject_id],
        "status": "not_started",
        "entered": 0,
        "students": 0,
        "teacher": None,
        "submitted_at": None,
        "returned": False,
    }


def own(ctx: Context) -> Any:
    """Sheets of the signed-in teacher, in the order of the exams."""
    mine = reach.own(ctx).subjects
    sections = {
        i: x
        for i, x in academics.sections(ctx, {section for section, _ in mine}).items()
        if reach.may(ctx, "mark.enter", x)
    }
    if not sections:
        return []
    exams = {
        e.id: e for y in {x.year.id for x in sections.values()} for e in setup.exams_of(ctx, y)
    }
    found = plans.load(ctx, {x.year_class_id for x in sections.values()})
    keys = [k for k in listing.required(found, sections.values()) if (k[1], k[2]) in mine]
    shown = Listing(ctx, sections, list(exams.values()))
    rows = listing.summaries(ctx, shown, exams, listing.states(ctx, shown, found, keys))
    order = {i: n for n, i in enumerate(exams)}
    return sorted(
        rows,
        key=lambda r: (order[r["exam_id"]], r["class_name"], r["section_name"] or "",
                       r["subject_name"]),
    )  # fmt: skip


def view(ctx: Context, exam_id: UUID, section_id: UUID, class_subject_id: UUID) -> Any:
    return _described(ctx, _find(ctx, exam_id, section_id, class_subject_id))


# Changes


def _open(
    ctx: Context, exam_id: UUID, section_id: UUID, subject_id: UUID, code: str
) -> tuple[Sheet, MarkSheet | None]:
    """The sheet, locked, at an open place and year.

    The school's setup is locked only against changes. Teachers do not wait for each other.
    """
    sheet = _find(ctx, exam_id, section_id, subject_id)
    academics.change_section(ctx, section_id, code, shared=True)
    row = _locked(ctx, sheet)
    return _find(ctx, exam_id, section_id, subject_id), row


def _locked(ctx: Context, sheet: Sheet) -> MarkSheet | None:
    query = select(MarkSheet).where(
        MarkSheet.exam_id == sheet.exam.id,
        MarkSheet.section_id == sheet.section.id,
        MarkSheet.class_subject_id == sheet.subject_id,
    )
    return ctx.db.scalars(
        query.with_for_update().execution_options(populate_existing=True)
    ).one_or_none()


def _record(ctx: Context, action: str, sheet: Sheet, row: MarkSheet, **new: Any) -> None:
    ctx.record(
        Event(
            action,
            "success",
            "mark_sheet",
            row.id,
            sheet.section.school_id,
            sheet.section.campus_id,
            new={**sheet.names, **new},
        )
    )


def _history(ctx: Context, row: MarkSheet, action: str, at: datetime, **values: Any) -> None:
    ctx.db.add(
        MarkChange(
            id=uuid7(),
            organization_id=ctx.organization.id,
            mark_sheet_id=row.id,
            action=action,
            by=ctx.user.id,
            at=at,
            **values,
        )
    )


def words(state: str, value: int | None) -> str | None:
    """A mark as people write it."""
    if state == "mark":
        return f"{(value or 0) / 100:g}"
    return None if state == "empty" else state


def _started(ctx: Context, sheet: Sheet) -> MarkSheet:
    """The new sheet. Two people may make it at the same moment."""
    made = ctx.db.execute(
        insert(MarkSheet)
        .values(
            id=uuid7(),
            organization_id=ctx.organization.id,
            exam_id=sheet.exam.id,
            year_class_id=sheet.section.year_class_id,
            section_id=sheet.section.id,
            class_subject_id=sheet.subject_id,
            status="in_progress",
        )
        .on_conflict_do_nothing(constraint="uq_mark_sheets_sheet")
        .returning(MarkSheet.id)
    ).one_or_none()
    row = _locked(ctx, sheet)
    assert row is not None  # noqa: S101  it was made above
    if made:
        _record(ctx, "marks.started", sheet, row)
    return row


def _checked(sheet: Sheet, body: s.MarksSave) -> None:
    """Mistakes of the program that sends them, not of the person who types."""
    known = {p.id for p in sheet.parts}
    ids = [x.student_id for x in body.students]
    if len(set(ids)) != len(ids):
        raise invalid("students", "listed_twice")
    for sent in body.students:
        parts = [m.part_id for m in sent.marks]
        if len(set(parts)) != len(parts) or not set(parts) <= known:
            raise invalid("marks", "unknown_part")
        if any((m.state == "mark") != (m.value is not None) for m in sent.marks):
            raise invalid("marks", "value_or_state")


def save(
    ctx: Context, exam_id: UUID, section_id: UUID, class_subject_id: UUID, body: s.MarksSave
) -> Any:
    """Marks of each student are saved or refused by themselves (FR-010)."""
    sheet, row = _open(ctx, exam_id, section_id, class_subject_id, "mark.enter")
    if not sheet.enters:
        raise access.denied("mark.enter_all", access.campus(
            sheet.section.school_id, sheet.section.campus_id))  # fmt: skip
    _checked(sheet, body)
    listed = students.named(ctx, sheet.section, sheet.listing.students(sheet.key))
    ids = [x.student_id for x in body.students]
    before = _marks(ctx, sheet, ids)
    if row is None:
        if not any(
            _differs(before[x.student_id].get(m.part_id), m) for x in body.students for m in x.marks
        ):
            return {"sheet": _described(ctx, sheet), "problems": []}
        row = _started(ctx, sheet)
        ctx.db.expire_all()
        before = _marks(ctx, sheet, ids)
    fixed = published_students(ctx, exam_id, ids)
    maximum = {p.id: p for p in sheet.parts}
    problems, changed, now = [], False, clock.now()
    for sent in body.students:
        own = before[sent.student_id]
        wanted = [m for m in sent.marks if _differs(own.get(m.part_id), m)]
        if sent.student_id not in listed:
            problems.append({"student_id": sent.student_id, "code": "not_listed", "part_id": None})
            continue
        if not wanted:
            continue  # sent again after a lost answer
        if row.status == "submitted":
            raise conflict("sheet_submitted")
        high = next((m for m in wanted if (m.value or 0) > maximum[m.part_id].maximum), None)
        code = None
        if sent.student_id in fixed:
            code = "published"
        elif sent.version != sum(m.version for m in own.values()):
            code = "changed"
        elif high:
            code = "above_maximum"
        if code:
            part = high.part_id if high and code == "above_maximum" else None
            problems.append({"student_id": sent.student_id, "code": code, "part_id": part})
            continue
        changed = True
        for mark in wanted:
            _write(ctx, sheet, row, own.get(mark.part_id), sent.student_id, mark, now)
    if changed:
        row.version += 1
    ctx.db.flush()
    return {"sheet": _described(ctx, sheet), "problems": problems}


def _differs(row: ExamMark | None, mark: s.Mark) -> bool:
    return (row.state, row.value) != (mark.state, mark.value) if row else mark.state != "empty"


def _write(
    ctx: Context,
    sheet: Sheet,
    row: MarkSheet,
    old: ExamMark | None,
    student_id: UUID,
    mark: s.Mark,
    now: datetime,
) -> None:
    before = words(old.state, old.value) if old else None
    _history(
        ctx,
        row,
        "changed" if before is not None else "entered",
        now,
        student_id=student_id,
        part=next(p.name for p in sheet.parts if p.id == mark.part_id),
        old=before,
        new=words(mark.state, mark.value),
    )
    if old is None:
        old = ExamMark(
            organization_id=ctx.organization.id,
            student_id=student_id,
            exam_part_id=mark.part_id,
            exam_id=sheet.exam.id,
            class_subject_id=sheet.subject_id,
            version=0,
        )
        ctx.db.add(old)
    old.mark_sheet_id = row.id
    old.state, old.value = mark.state, mark.value
    old.entered_by, old.entered_at = ctx.user.id, now
    old.version += 1


def submit(
    ctx: Context, exam_id: UUID, section_id: UUID, class_subject_id: UUID, body: s.Submit
) -> Any:
    sheet, row = _open(ctx, exam_id, section_id, class_subject_id, "mark.enter")
    if not sheet.enters:
        raise access.denied("mark.enter_all", access.campus(
            sheet.section.school_id, sheet.section.campus_id))  # fmt: skip
    state = _state(ctx, sheet)
    missing = [i for i in state.listed if i not in state.complete]
    if missing:
        known = students.named(ctx, sheet.section, missing)
        fields = {"students": ", ".join(p.name for p in list(known.values())[:20])}
        if len(known) < len(missing):  # those who moved on, whom the teacher no longer sees
            fields["others"] = str(len(missing) - len(known))
        raise AppError(409, "marks_missing", fields=fields)
    if row is None:
        raise conflict("marks_missing")
    if row.status == "submitted":
        raise conflict("sheet_submitted")
    if row.version != body.version:
        raise conflict("changed")
    row.status, row.version = "submitted", row.version + 1
    row.submitted_by, row.submitted_at, row.return_note = ctx.user.id, clock.now(), None
    _history(ctx, row, "submitted", row.submitted_at)
    ctx.db.flush()
    _record(ctx, "marks.submitted", sheet, row, students=len(state.listed))
    return _described(ctx, sheet)


def return_(
    ctx: Context, exam_id: UUID, section_id: UUID, class_subject_id: UUID, body: s.Return
) -> Any:
    sheet, row = _open(ctx, exam_id, section_id, class_subject_id, "result.publish")
    if not reach.publisher(ctx, sheet.section):
        raise not_found()
    if row is None or row.version != body.version or row.status != "submitted":
        raise conflict("changed")
    listed = sheet.listing.students(sheet.key)
    if listed.keys() <= published_students(ctx, exam_id, listed):
        raise conflict("result_published")
    row.status, row.version, row.return_note = "in_progress", row.version + 1, body.note
    _history(ctx, row, "returned", clock.now(), note=body.note)
    ctx.db.flush()
    _record(ctx, "marks.returned", sheet, row, note=body.note)
    return _described(ctx, sheet)


def history(ctx: Context, exam_id: UUID, section_id: UUID, class_subject_id: UUID) -> Any:
    """The newest 500 changes. Names appear only for students whom the person may see."""
    sheet = _find(ctx, exam_id, section_id, class_subject_id)
    row = MarkChange
    rows = ctx.db.scalars(
        select(row)
        .join(MarkSheet, MarkSheet.id == row.mark_sheet_id)
        .where(
            MarkSheet.exam_id == exam_id,
            MarkSheet.section_id == section_id,
            MarkSheet.class_subject_id == class_subject_id,
        )
        .order_by(row.at.desc(), row.id.desc())
        .limit(500)
    ).all()
    people = students.named(ctx, sheet.section, {r.student_id for r in rows if r.student_id})
    by = identity.get_users(ctx.db, {r.by for r in rows})
    return [
        {
            "at": r.at,
            "by": by[r.by].full_name,
            "student_name": people[r.student_id].name if r.student_id else None,
            "part": r.part,
            "old": r.old,
            "new": r.new,
            "action": r.action,
            "note": r.note,
        }
        for r in rows
        if r.student_id is None or r.student_id in people
    ]


def add_student(ctx: Context, exam_id: UUID, body: s.ExtraStudent) -> None:
    """For a student who came to the class after the exam, or missed it elsewhere (R5)."""
    exam = setup.find_exam(ctx, exam_id)
    section = academics.sections(ctx, [body.section_id]).get(body.section_id)
    year = academics.find_year(ctx, exam.year_id)
    reach.view_school(ctx, year.school_id)
    if section is None or section.year.id != exam.year_id:
        raise invalid("section_id", "unknown")
    section = academics.change_section(ctx, section.id, "mark.enter_all")
    if body.student_id not in students.many(ctx, [body.student_id]):
        raise invalid("student_id", "unknown")
    seen = students.see(ctx, body.student_id)
    sections = _class_sections(ctx, section)
    stays = students.stays(ctx, [section.id], year.starts_on, year.ends_on)
    if body.student_id not in {x.student_id for x in stays}:
        raise invalid("student_id", "unknown")
    if body.student_id in Listing(ctx, sections, [exam]).placed[exam_id]:
        raise invalid("student_id", "already_listed")
    ctx.db.add(
        ExtraExamStudent(
            organization_id=ctx.organization.id,
            exam_id=exam_id,
            student_id=body.student_id,
            year_class_id=section.year_class_id,
            section_id=section.id,
            reason=body.reason,
            added_by=ctx.user.id,
        )
    )
    ctx.db.flush()
    new = {
        "exam": exam.name,
        "class": section.class_name,
        "section": section.name,
        "reason": body.reason,
    }
    students.record(ctx, seen, "marks.student_added", new=new)


def _class_sections(ctx: Context, section: SectionInfo) -> dict[UUID, SectionInfo]:
    return academics.section_ids(ctx, section.year.id, section.class_id)
