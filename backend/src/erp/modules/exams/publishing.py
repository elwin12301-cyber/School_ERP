"""Progress, previewing and publishing (Story 3).

This is the only file that issues report cards, also when a correction issues one again.
"""

from datetime import datetime
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import func, select

from erp.core import events, idempotency
from erp.core.errors import AppError, conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import SectionInfo
from erp.modules.access import public as access
from erp.modules.audit.public import Event
from erp.modules.exams import calculation, listing, plans, reach, releases, rules, setup
from erp.modules.exams import schemas as s
from erp.modules.exams.listing import Listing
from erp.modules.exams.models import Publication, ReportCard
from erp.modules.identity import public as identity

NEEDED = ("result.view_all", "student.view_all")


def progress(ctx: Context, campus_id: UUID, exam_id: UUID) -> Any:
    """Every sheet of an exam at a campus."""
    school_id = ctx.grants.hierarchy.campus_schools.get(campus_id)
    if school_id is None or not ctx.grants.allows(
        "result.view_all", access.campus(school_id, campus_id)
    ):
        raise not_found()
    exam = setup.find_exam(ctx, exam_id)
    if exam.school_id != school_id:
        raise not_found()
    sections = {
        i: x
        for i, x in academics.section_ids(ctx, exam.year_id).items()
        if x.campus_id == campus_id
    }
    found = plans.load(ctx, {x.year_class_id for x in sections.values()})
    keys = [k for k in listing.required(found, sections.values()) if k[0] == exam_id]
    shown = Listing(ctx, sections, [exam])
    states = listing.states(ctx, shown, found, keys)
    sheets = listing.summaries(ctx, shown, {exam_id: exam}, states)
    published: dict[UUID, datetime] = {
        section_id: at
        for section_id, at in ctx.db.execute(
            select(Publication.section_id, func.max(Publication.published_at))
            .where(Publication.kind == "exam", Publication.period_id == exam_id)
            .group_by(Publication.section_id)
        )
    }
    result = []
    for i, x in sections.items():
        own = [states[k] for k in keys if k[1] == i and states[k].listed]
        if own:
            result.append(
                {
                    "section_id": i,
                    "class_name": x.class_name,
                    "section_name": x.name,
                    "submitted": sum(state.done for state in own),
                    "required": len(own),
                    "published_at": published.get(i),
                }
            )
    return {"exam_id": exam_id, "sheets": sheets, "sections": result}


def _section(ctx: Context, section_id: UUID) -> SectionInfo:
    section = reach.whole_section(ctx, section_id)
    for code in ("result.publish", *NEEDED):
        access.require(ctx.grants, code, access.campus(section.school_id, section.campus_id))
    return section


def preview(ctx: Context, section_id: UUID, kind: str, period_id: UUID) -> Any:
    section = _section(ctx, section_id)
    found = calculation.work_out(ctx, section, kind, period_id)
    return {
        "section_id": section_id,
        "kind": kind,
        "period_id": period_id,
        "students": sorted(
            (
                {"student_id": i, "content": content, "notices": found.notices[i]}
                for i, content in found.contents.items()
            ),
            key=lambda r: r["content"]["roll_number"] or 10_000,
        ),
        "missing": found.missing,
        "required_missing": found.required_missing,
        "digest": found.digest,
    }


def publish(ctx: Context, section_id: UUID, key: str, body: s.Publish) -> Any:
    """Publish exactly what the person saw (research R7)."""
    section = _section(ctx, section_id)
    if body.release_at:
        releases.require_later(body.release_at)
    asked = {"section": str(section_id), **body.model_dump(mode="json")}
    if earlier := idempotency.previous(ctx.db, "publishResults", key, asked):
        return _described(ctx, [ctx.db.get_one(Publication, earlier)])[0]
    # Marks are saved under a shared lock of the school, so none can change from here on.
    section = academics.change_section(ctx, section_id, "result.publish")
    found = calculation.work_out(ctx, section, body.kind, body.period_id)
    if not found.contents:
        if found.published:
            raise conflict("already_published")
        raise invalid("period_id", "no_students")
    if found.missing:
        names = sorted({f"{m['exam_name']}: {m['subject_name']}" for m in found.missing})
        raise AppError(409, "sheets_missing", fields={"sheets": ", ".join(names[:20])})
    if found.required_missing:
        raise conflict("remarks_missing", count=str(found.required_missing))
    if found.digest != body.digest:
        raise conflict("preview_changed")
    period = found.period
    row = Publication(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=section.school_id,
        campus_id=section.campus_id,
        year_id=section.year.id,
        year_class_id=section.year_class_id,
        section_id=section_id,
        kind=period.kind,
        period_id=period.id,
        exam_id=period.id if period.kind == "exam" else None,
        term_id=period.id if period.kind == "term" else None,
        period_name=period.name,
        exam_ids=[e.id for e in period.exams],
        scale_ids=[UUID(i) for i in found.rules["scale_ids"]],
        rules=found.rules,
        published_by=ctx.user.id,
    )
    ctx.db.add(row)
    ctx.db.flush()
    ctx.db.add_all(
        _card(ctx, row, student_id, 1, content, None)
        for student_id, content in found.contents.items()
    )
    ctx.db.flush()
    ctx.db.refresh(row)
    idempotency.remember(ctx.db, "publishResults", key, asked, row.id)
    new: dict[str, Any] = {"period": period.name, "students": len(found.contents)}
    if body.release_at:
        releases.add(ctx, row, body.release_at)
        new["release_at"] = body.release_at.isoformat()
    record(ctx, "result.published", section, **new)
    events.report(ctx.db, "result", publication_id=row.id)
    return _described(ctx, [row])[0]


def _card(
    ctx: Context,
    publication: Publication,
    student_id: UUID,
    revision: int,
    content: dict[str, Any],
    correction_id: UUID | None,
) -> ReportCard:
    return ReportCard(
        id=uuid7(),
        organization_id=ctx.organization.id,
        publication_id=publication.id,
        student_id=student_id,
        kind=publication.kind,
        period_id=publication.period_id,
        revision=revision,
        content=content,
        correction_id=correction_id,
    )


def issue_again(
    ctx: Context, card: ReportCard, correction_id: UUID, content: dict[str, Any]
) -> ReportCard:
    """A new revision of a report card, after an approved correction (FR-021)."""
    publication = ctx.db.get_one(Publication, card.publication_id)
    if publication.rules["ranks"]:
        others = calculation.latest_cards(
            ctx, card.kind, card.period_id, section_id=publication.section_id
        )
        percents = {i: c.content["percent"] for i, c in others.items()}
        percents[card.student_id] = content["percent"]
        content = {**content, "rank": rules.ranks(percents)[card.student_id]}
    row = _card(ctx, publication, card.student_id, card.revision + 1, content, correction_id)
    ctx.db.add(row)
    ctx.db.flush()
    return row


def record(ctx: Context, action: str, section: SectionInfo, **new: Any) -> None:
    ctx.record(
        Event(
            action,
            "success",
            "section",
            section.id,
            section.school_id,
            section.campus_id,
            new={
                "year": section.year.name,
                "class": section.class_name,
                "section": section.name,
                **new,
            },
        )
    )


def _described(ctx: Context, rows: list[Publication]) -> list[dict[str, Any]]:
    people = identity.get_users(ctx.db, {r.published_by for r in rows})
    counts: dict[UUID, int] = {
        id_: count
        for id_, count in ctx.db.execute(
            select(ReportCard.publication_id, func.count(ReportCard.student_id.distinct()))
            .where(ReportCard.publication_id.in_([r.id for r in rows]))
            .group_by(ReportCard.publication_id)
        )
    }
    return [
        {
            "id": r.id,
            "section_id": r.section_id,
            "kind": r.kind,
            "period_id": r.period_id,
            "period_name": r.period_name,
            "students": counts[r.id],
            "by": people[r.published_by].full_name,
            "at": r.published_at,
        }
        for r in rows
    ]


def described(ctx: Context, row: Publication) -> dict[str, Any]:
    return _described(ctx, [row])[0]


def listing_of(ctx: Context, section_id: UUID) -> Any:
    reach.results_section(ctx, section_id)
    query = select(Publication).where(Publication.section_id == section_id)
    return _described(ctx, list(ctx.db.scalars(query.order_by(Publication.published_at.desc()))))
