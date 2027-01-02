"""What families see of exams (feature 007, FR-008 to FR-010). Only the portal makes a `Child`."""

from collections.abc import Collection
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select

from erp.adapters import storage
from erp.core import clock
from erp.core.errors import not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import SectionInfo
from erp.modules.exams import card_file
from erp.modules.exams.listing import Listing
from erp.modules.exams.models import Exam, ExamPaper, Publication, ReportCard, ResultRelease
from erp.modules.students import public as students
from erp.modules.students.public import Child

__all__ = ["card", "card_as_file", "cards", "papers", "published"]


def published(
    ctx: Context, publication_id: UUID
) -> tuple[UUID, list[UUID], datetime | None] | None:
    """School, students and release time of a publication, for notices (feature 010)."""
    row = ctx.db.get(Publication, publication_id)
    if row is None:
        return None
    query = select(ReportCard.student_id).where(ReportCard.publication_id == row.id)
    release = select(ResultRelease.release_at).where(ResultRelease.publication_id == row.id)
    return row.school_id, list(ctx.db.scalars(query.distinct())), ctx.db.scalar(release)


def _visible(ctx: Context, child: Child) -> list[tuple[ReportCard, Publication]]:
    """The newest card of each exam, term and year, once its time has come, newest first."""
    row = ReportCard
    newest = (
        select(row.id)
        .distinct(row.kind, row.period_id)
        .where(row.student_id == child.student_id)
        .order_by(row.kind, row.period_id, row.revision.desc())
    )
    query = (
        select(row, Publication, ResultRelease.release_at)
        .join(Publication, Publication.id == row.publication_id)
        .outerjoin(ResultRelease, ResultRelease.publication_id == row.publication_id)
        .where(row.id.in_(newest), Publication.school_id == child.school_id)
        .order_by(row.issued_at.desc(), row.id.desc())
    )
    now = clock.now()
    return [(c, p) for c, p, at in ctx.db.execute(query) if at is None or at <= now]


def cards(ctx: Context, child: Child) -> list[dict[str, Any]]:
    return [
        {
            "report_card_id": c.id,
            "year_name": c.content["year_name"],
            "period_name": c.content["period_name"],
            "issued_at": c.issued_at,
            "revised": c.revision > 1,
        }
        for c, _ in _visible(ctx, child)
    ]


def _printed(content: dict[str, Any], shown: dict[str, bool]) -> dict[str, Any]:
    """What the school prints. The rest is not sent at all, so it cannot be found in the answer."""
    result = {**content, "card": shown}
    if not shown["marks"]:
        result["percent"] = None
        result["subjects"] = [{**x, "exams": [], "percent": None} for x in content["subjects"]]
    if not shown["grades"]:
        result["grade"] = None
        result["subjects"] = [{**x, "grade": None} for x in result["subjects"]]
    if not shown["attendance"]:
        result["attendance"] = None
    if not shown["areas"]:
        result["areas"] = []
    if not shown["remarks"]:
        result["remark"] = None
    if not shown["ranks"]:
        result["rank"] = None
    return result


def card(ctx: Context, child: Child, report_card_id: UUID) -> dict[str, Any]:
    for row, publication in _visible(ctx, child):
        if row.id == report_card_id:
            return {
                "id": row.id,
                "revised": row.revision > 1,
                "issued_at": row.issued_at,
                "content": _printed(row.content, publication.rules["card"]),
            }
    raise not_found()


def card_as_file(ctx: Context, child: Child, report_card_id: UUID) -> bytes:
    """An issued card never changes, so its file is made once (research R5)."""
    found = card(ctx, child, report_card_id)
    data = storage.keep(
        ctx.organization.id,
        "report-card",
        f"{report_card_id}.pdf",
        lambda: card_file.make(found["content"], found["issued_at"], found["revised"]),
    )
    new = {"period": found["content"]["period_name"]}
    students.record(ctx, child.seen, "report_card.downloaded", new=new)
    return data


def papers(ctx: Context, child: Child) -> list[dict[str, Any]]:
    """Papers from today on, of the subjects that the child takes."""
    now = academics.today(ctx)
    places = students.places_of(ctx, child, now, now.replace(year=now.year + 2, day=1))
    sections = academics.sections(ctx, {section for _, _, section in places})
    rows = ctx.db.execute(
        select(ExamPaper, Exam)
        .join(Exam, Exam.id == ExamPaper.exam_id)
        .where(
            ExamPaper.year_class_id.in_({x.year_class_id for x in sections.values()}),
            ExamPaper.on >= now,
        )
        .order_by(ExamPaper.on, ExamPaper.starts_at, ExamPaper.id)
    ).all()
    taken, names = _subjects(ctx, child, sections.values())
    result = []
    for paper, exam in rows:
        here = any(
            first <= paper.on <= last and sections[section].year_class_id == paper.year_class_id
            for first, last, section in places
        )
        if here and paper.class_subject_id in taken:
            result.append(
                {
                    "exam_name": exam.name,
                    "subject_name": names[paper.class_subject_id],
                    "title": paper.title,
                    "on": paper.on,
                    "starts_at": paper.starts_at,
                    "ends_at": paper.ends_at,
                    "room": paper.room,
                }
            )
    return result


def _subjects(
    ctx: Context, child: Child, sections: Collection[SectionInfo]
) -> tuple[set[UUID], dict[UUID, str]]:
    listing = Listing(ctx, {x.id: x for x in sections}, [])
    chosen = students.chosen_subjects(ctx, listing.classes, [child.student_id])
    taken = {i for found in listing.compulsory.values() for i in found}
    return taken | {i for found in chosen.values() for i in found}, listing.names
