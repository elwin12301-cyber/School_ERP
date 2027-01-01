"""Correcting something published: asked for by one person, approved by another (Story 5, R9)."""

from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import or_, select

from erp.core import clock, idempotency, paging
from erp.core.errors import AppError, conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import SectionInfo
from erp.modules.access import public as access
from erp.modules.exams import assessments, calculation, publishing, reach, results
from erp.modules.exams import schemas as s
from erp.modules.exams.models import (
    ExamMark,
    MarkChange,
    Publication,
    ReportCard,
    ResultCorrection,
    StudentAssessment,
)
from erp.modules.exams.sheets import words
from erp.modules.identity import public as identity
from erp.modules.students import public as students


def _containing(ctx: Context, row: ResultCorrection) -> list[ReportCard]:
    """The current report cards of the student that show what is corrected."""
    card = ReportCard
    query = (
        select(card, Publication.exam_ids)
        .join(Publication, Publication.id == card.publication_id)
        .distinct(card.kind, card.period_id)
        .where(card.student_id == row.student_id)
        .order_by(card.kind, card.period_id, card.revision.desc())
    )
    found = ctx.db.execute(query).all()
    if row.kind == "mark":
        exam_id = UUID(row.details["exam_id"])
        return [c for c, exam_ids in found if exam_id in exam_ids]
    wanted = (row.details["kind"], UUID(row.details["period_id"]))
    return [c for c, _ in found if (c.kind, c.period_id) == wanted]


def _described(ctx: Context, rows: list[ResultCorrection]) -> list[dict[str, Any]]:
    cards = {
        c.id: c
        for c in ctx.db.scalars(
            select(ReportCard).where(ReportCard.id.in_({r.report_card_id for r in rows}))
        )
    }
    seen = students.many(ctx, {r.student_id for r in rows})
    people = identity.get_users(
        ctx.db, {r.asked_by for r in rows} | {r.decided_by for r in rows if r.decided_by}
    )
    result = []
    for r in rows:
        if r.student_id not in seen:
            continue
        content = cards[r.report_card_id].content
        may = r.asked_by != ctx.user.id and ctx.grants.allows(
            "result.approve", access.campus(r.school_id, r.campus_id)
        )
        label = content["class_name"]
        if content["section_name"]:
            label += f" {content['section_name']}"
        result.append(
            {
                "id": r.id,
                "student_id": r.student_id,
                "full_name": seen[r.student_id].name,
                "class_name": label,
                "subject": r.subject,
                "what": r.what,
                "old": r.old,
                "new": r.new,
                "reason": r.reason,
                "status": r.status,
                "asked_by": people[r.asked_by].full_name,
                "asked_at": r.created_at,
                "decided_by": people[r.decided_by].full_name if r.decided_by else None,
                "decided_at": r.decided_at,
                "note": r.note,
                "cards": len(_containing(ctx, r)),
                "may_decide": may and r.status == "waiting",
                "version": r.version,
            }
        )
    return result


def _open(ctx: Context, section: SectionInfo) -> None:
    """Nothing changes at a suspended place. A closed year is allowed, if approved by someone who
    may reopen it."""
    if section.school_id not in ctx.grants.hierarchy.active_schools:
        raise conflict("school_suspended")
    if section.campus_id not in ctx.grants.hierarchy.active_campuses:
        raise conflict("status_conflict")
    academics.lock(ctx, section.school_id)


def ask(ctx: Context, report_card_id: UUID, key: str, body: s.CorrectionCreate) -> Any:
    card, publication, section = results.find_card(ctx, report_card_id)
    seen = students.many(ctx, [card.student_id]).get(card.student_id)
    everything = bool(results.whole(ctx, card.student_id, [section.id]))
    taught = {subject for place, subject in reach.own(ctx).subjects if place == section.id}
    if seen is None or not (everything or (taught and reach.may(ctx, "result.view", section))):
        raise not_found()
    scope = access.campus(section.school_id, section.campus_id)
    access.require(ctx.grants, "result.correct", scope)
    _open(ctx, section)
    asked = {"card": str(report_card_id), **body.model_dump(mode="json")}
    if earlier := idempotency.previous(ctx.db, "askCorrection", key, asked):
        return _described(ctx, [ctx.db.get_one(ResultCorrection, earlier)])[0]
    newest = calculation.latest_cards(
        ctx, card.kind, card.period_id, student_ids=[card.student_id]
    )[card.student_id]
    if newest.id != card.id:
        raise conflict("changed")
    row = ResultCorrection(
        id=uuid7(),
        organization_id=ctx.organization.id,
        report_card_id=card.id,
        student_id=card.student_id,
        school_id=section.school_id,
        campus_id=section.campus_id,
        kind=body.kind,
        details={},
        reason=body.reason,
        status="waiting",
        asked_by=ctx.user.id,
        version=1,
    )
    if body.kind == "mark":
        _mark(ctx, row, card, publication, body, None if everything else taught)
    elif not everything:
        raise not_found()
    else:
        _assessment(row, card, publication, body)
    if row.old == row.new:
        raise invalid("value" if body.kind == "mark" else body.kind, "same")
    ctx.db.add(row)
    ctx.db.flush()
    ctx.db.refresh(row)
    idempotency.remember(ctx.db, "askCorrection", key, asked, row.id)
    _record(ctx, seen, row, "asked", reason=row.reason)
    return _described(ctx, [row])[0]


def _mark(
    ctx: Context,
    row: ResultCorrection,
    card: ReportCard,
    publication: Publication,
    body: s.CorrectionCreate,
    only: set[UUID] | None,
) -> None:
    if body.part_id is None:
        raise invalid("part_id", "required")
    if body.state is None or (body.state == "mark") != (body.value is not None):
        raise invalid("value", "required")
    names = {x["id"]: x["name"] for x in publication.rules["subjects"]}
    for exam in publication.rules["exams"]:
        for subject_id, parts in exam["subjects"].items():
            for part in parts:
                if part["id"] != str(body.part_id):
                    continue
                if only is not None and UUID(subject_id) not in only:
                    raise not_found()
                if (body.value or 0) > part["maximum"]:
                    raise invalid("value", "above_maximum")
                mark = _current(ctx, card.student_id, body.part_id)
                row.target, row.subject = f"mark:{part['id']}", names[subject_id]
                row.what = f"{exam['name']}: {part['name']}"
                row.old, row.new = words(mark.state, mark.value), words(body.state, body.value)
                row.details = {
                    "exam_id": exam["id"],
                    "part_id": part["id"],
                    "part": part["name"],
                    "state": body.state,
                    "value": body.value,
                }
                return
    raise invalid("part_id", "unknown")


def _current(ctx: Context, student_id: UUID, part_id: UUID) -> ExamMark:
    query = select(ExamMark).where(
        ExamMark.student_id == student_id, ExamMark.exam_part_id == part_id
    )
    row = ctx.db.scalars(query).one_or_none()
    if row is None or row.state == "empty":
        raise invalid("part_id", "unknown")
    return row


def _assessment(
    row: ResultCorrection, card: ReportCard, publication: Publication, body: s.CorrectionCreate
) -> None:
    where = {"kind": card.kind, "period_id": str(card.period_id)}
    if body.kind == "remark":
        if body.remark is None:
            raise invalid("remark", "required")
        row.target, row.what = f"remark:{card.kind}:{card.period_id}", "Remark"
        row.old, row.new, row.details = card.content["remark"], body.remark, where
        return
    area = next((a for a in card.content["areas"] if a["area_id"] == str(body.area_id)), None)
    if area is None:
        raise invalid("area_id", "unknown")
    if body.grade is None or body.grade not in publication.rules["area_grades"]:
        raise invalid("grade", "unknown")
    row.target = f"area:{card.kind}:{card.period_id}:{area['area_id']}"
    row.what, row.old, row.new = area["name"], area["grade"], body.grade
    row.details = {**where, "area_id": area["area_id"]}


def _record(
    ctx: Context, seen: students.Seen, row: ResultCorrection, result: str, **new: Any
) -> None:
    students.record(
        ctx,
        seen,
        f"result.correction_{result}",
        old={"value": row.old},
        new={"what": row.what, "subject": row.subject, "value": row.new, **new},
    )


def listing(
    ctx: Context, school_id: UUID, status: str | None, student_id: UUID | None, cursor: str | None
) -> Any:
    """Requests at the campuses whose results the person sees, and the person's own."""
    grants = ctx.grants
    if school_id not in grants.hierarchy.school_names or not grants.holds_in_school(
        "result.view", school_id
    ):
        raise not_found()
    row = ResultCorrection
    campuses = [
        campus
        for campus, school in grants.hierarchy.campus_schools.items()
        if school == school_id
        and grants.allows("result.view_all", access.campus(school_id, campus))
    ]
    query = select(row).where(
        row.school_id == school_id,
        or_(row.campus_id.in_(campuses), row.asked_by == ctx.user.id),
    )
    if status:
        query = query.where(row.status == status)
    if student_id:
        query = query.where(row.student_id == student_id)
    rows, following = paging.page(ctx.db, query, row.id, cursor, 50)
    return {"items": _described(ctx, rows), "next_cursor": following}


def _find(
    ctx: Context, id_: UUID, code: str
) -> tuple[students.Seen, SectionInfo, ResultCorrection]:
    query = select(ResultCorrection).where(ResultCorrection.id == id_)
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    scope = access.campus(row.school_id, row.campus_id)
    mine = row.asked_by == ctx.user.id
    if not mine and not ctx.grants.allows("result.view_all", scope):
        raise not_found()
    seen = students.see(ctx, row.student_id)
    access.require(ctx.grants, code, scope)
    section = results.find_card(ctx, row.report_card_id)[2]
    _open(ctx, section)
    row = ctx.db.scalars(query).one()
    if row.status != "waiting":
        raise conflict("already_decided")
    return seen, section, row


def decide(ctx: Context, correction_id: UUID, body: s.Decision) -> Any:
    seen, section, row = _find(ctx, correction_id, "result.approve")
    if row.asked_by == ctx.user.id:
        raise AppError(403, "own_request")
    if row.version != body.version:
        raise conflict("changed")
    if not body.approve and not body.note:
        raise AppError(422, "reason_required", fields={"note": "required"})
    if section.year.status == "closed":
        access.require(ctx.grants, "academic.reopen", access.school(row.school_id))
    row.version += 1
    row.status = "approved" if body.approve else "refused"
    row.decided_by, row.decided_at, row.note = ctx.user.id, clock.now(), body.note
    ctx.db.flush()
    issued = _carry_out(ctx, section, row) if body.approve else 0
    _record(ctx, seen, row, row.status, note=body.note, cards=issued)
    return _described(ctx, [row])[0]


def _carry_out(ctx: Context, section: SectionInfo, row: ResultCorrection) -> int:
    """Change the mark, grade or remark, and issue every report card that shows it again."""
    cards = _containing(ctx, row)
    if row.kind == "mark":
        _change_mark(ctx, row)
        marks = calculation.marks_of(ctx, _exams(ctx, cards), [row.student_id])[row.student_id]
        for card in cards:
            kept = ctx.db.get_one(Publication, card.publication_id).rules
            figures = calculation.recalculate(kept, row.student_id, marks)
            publishing.issue_again(ctx, card, row.id, {**card.content, **figures})
        return len(cards)
    for card in cards:
        content = dict(card.content)
        if row.kind == "remark":
            if content["remark"] != row.old:
                raise conflict("changed")
            content["remark"] = row.new
        else:
            id_ = row.details["area_id"]
            if next(a["grade"] for a in content["areas"] if a["area_id"] == id_) != row.old:
                raise conflict("changed")
            content["areas"] = [
                {**a, "grade": row.new} if a["area_id"] == id_ else a for a in content["areas"]
            ]
        _change_assessment(ctx, section, row)
        publishing.issue_again(ctx, card, row.id, content)
    return len(cards)


def _exams(ctx: Context, cards: list[ReportCard]) -> set[UUID]:
    query = select(Publication.exam_ids).where(
        Publication.id.in_({c.publication_id for c in cards})
    )
    return {i for exam_ids in ctx.db.scalars(query) for i in exam_ids}


def _change_mark(ctx: Context, row: ResultCorrection) -> None:
    mark = _current(ctx, row.student_id, UUID(row.details["part_id"]))
    if words(mark.state, mark.value) != row.old:
        raise conflict("changed")
    mark.state, mark.value = row.details["state"], row.details["value"]
    mark.version += 1
    # The change belongs to the person who asked. The approval is in the request itself.
    mark.entered_by, mark.entered_at = row.asked_by, clock.now()
    ctx.db.add(
        MarkChange(
            id=uuid7(),
            organization_id=ctx.organization.id,
            mark_sheet_id=mark.mark_sheet_id,
            student_id=row.student_id,
            part=row.details["part"],
            action="corrected",
            old=row.old,
            new=row.new,
            note=row.reason,
            by=row.asked_by,
            at=mark.entered_at,
        )
    )
    ctx.db.flush()


def _change_assessment(ctx: Context, section: SectionInfo, row: ResultCorrection) -> None:
    kind, period_id = row.details["kind"], UUID(row.details["period_id"])
    found = calculation.assessments(
        ctx, section.year_class_id, kind, period_id, [row.student_id]
    ).get(row.student_id)
    if found is None:
        one = StudentAssessment(
            id=uuid7(),
            organization_id=ctx.organization.id,
            student_id=row.student_id,
            year_class_id=section.year_class_id,
            kind=kind,
            period_id=period_id,
            version=0,
        )
        ctx.db.add(one)
        found = (one, {})
    one, grades = found
    one.version += 1
    if row.kind == "remark":
        one.remark = row.new
        ctx.db.flush()
        return
    ctx.db.flush()
    wanted = {**grades, UUID(row.details["area_id"]): row.new}
    assessments.write_grades(ctx, row.school_id, one.id, wanted)


def withdraw(ctx: Context, correction_id: UUID) -> Any:
    seen, _, row = _find(ctx, correction_id, "result.correct")
    if row.asked_by != ctx.user.id:
        raise not_found()
    row.status = "withdrawn"
    row.version += 1
    ctx.db.flush()
    _record(ctx, seen, row, "withdrawn")
    return _described(ctx, [row])[0]
