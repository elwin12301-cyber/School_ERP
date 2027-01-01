"""Report cards and result sheets, always read from what was issued (Stories 4 and 8)."""

from collections import Counter
from collections.abc import Collection
from typing import Any
from uuid import UUID

from sqlalchemy import select

from erp.adapters import spreadsheet
from erp.core.errors import not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import SectionInfo
from erp.modules.access import public as access
from erp.modules.exams import calculation, publishing, reach
from erp.modules.exams.models import Publication, ReportCard, ResultCorrection
from erp.modules.exams.rules import figure
from erp.modules.students import public as students


def _described(
    ctx: Context, cards: Collection[ReportCard], subjects: set[UUID] | None = None
) -> list[dict[str, Any]]:
    """Report cards as they were issued, or only some subjects of them."""
    ids = {c.student_id for c in cards}
    row = ReportCard
    newest: dict[tuple[UUID, UUID], int] = {}
    query = select(row.student_id, row.period_id, row.revision).where(row.student_id.in_(ids))
    for student_id, period_id, revision in ctx.db.execute(query):
        key = (student_id, period_id)
        newest[key] = max(revision, newest.get(key, 0))
    asked = select(row.student_id, row.period_id).join(
        ResultCorrection, ResultCorrection.report_card_id == row.id
    )
    waiting = {
        (student_id, period_id)
        for student_id, period_id in ctx.db.execute(
            asked.where(row.student_id.in_(ids), ResultCorrection.status == "waiting")
        )
    }
    options: dict[UUID, Any] = {
        id_: rules
        for id_, rules in ctx.db.execute(
            select(Publication.id, Publication.rules).where(
                Publication.id.in_({c.publication_id for c in cards})
            )
        )
    }
    return [
        {
            "id": c.id,
            "student_id": c.student_id,
            "publication_id": c.publication_id,
            "revision": c.revision,
            "latest": c.revision == newest[(c.student_id, c.period_id)],
            "issued_at": c.issued_at,
            "content": c.content if subjects is None else _part_of(c.content, subjects),
            "card": options[c.publication_id]["card"],
            "area_grades": options[c.publication_id]["area_grades"],
            "open_correction": (c.student_id, c.period_id) in waiting,
        }
        for c in cards
    ]


def _part_of(content: dict[str, Any], subjects: set[UUID]) -> dict[str, Any]:
    """What a subject teacher sees: the own subjects, and nothing that tells about others."""
    shown = {str(i) for i in subjects}
    return {
        **content,
        "subjects": [x for x in content["subjects"] if x["class_subject_id"] in shown],
        **dict.fromkeys(("percent", "grade", "passed", "rank", "attendance", "remark")),
        "areas": [],
        "left_out": [],
    }


def _cards(ctx: Context, section: SectionInfo, kind: str, period_id: UUID) -> list[ReportCard]:
    """The current cards of a section, of students whom the person may see, by roll number."""
    found = calculation.latest_cards(ctx, kind, period_id, section_id=section.id)
    people = students.named(ctx, section, found)
    order = {i: n for n, i in enumerate(people)}
    return sorted(
        (c for i, c in found.items() if i in people),
        key=lambda c: (c.content["roll_number"] or 10_000, order[c.student_id]),
    )


def _publication(ctx: Context, section: SectionInfo, kind: str, period_id: UUID) -> Publication:
    row = Publication
    query = (
        select(row)
        .where(row.section_id == section.id, row.kind == kind, row.period_id == period_id)
        .order_by(row.published_at.desc())
        .limit(1)
    )
    found = ctx.db.scalars(query).one_or_none()
    if found is None:
        raise not_found()
    return found


def section_cards(ctx: Context, section_id: UUID, kind: str, period_id: UUID) -> Any:
    section = reach.whole_section(ctx, section_id)
    _publication(ctx, section, kind, period_id)
    return _described(ctx, _cards(ctx, section, kind, period_id))


def student_cards(ctx: Context, student_id: UUID) -> Any:
    """Every issue of every report card, newest first, where the person sees them whole."""
    students.see(ctx, student_id)
    query = (
        select(ReportCard, Publication.section_id)
        .join(Publication, Publication.id == ReportCard.publication_id)
        .where(ReportCard.student_id == student_id)
        .order_by(ReportCard.issued_at.desc(), ReportCard.id.desc())
    )
    rows = ctx.db.execute(query).all()
    seen = whole(ctx, student_id, {section_id for _, section_id in rows})
    return _described(ctx, [card for card, section_id in rows if section_id in seen])


def whole(ctx: Context, student_id: UUID, section_ids: Collection[UUID]) -> set[UUID]:
    """Sections whose report card of this student the person sees.

    A class teacher also sees the earlier cards of a student who is in the own section today.
    """
    mine, now = reach.own(ctx), academics.today(ctx)
    here = {x.student_id for x in students.stays(ctx, mine.sections, now, now)}
    return {
        i
        for i, section in academics.sections(ctx, section_ids).items()
        if reach.sees_everything(ctx, section, mine)
        or (student_id in here and reach.may(ctx, "result.view", section))
    }


def find_card(ctx: Context, report_card_id: UUID) -> tuple[ReportCard, Publication, SectionInfo]:
    """Any report card. The caller decides whether the person may see it."""
    row = ctx.db.scalars(select(ReportCard).where(ReportCard.id == report_card_id)).one_or_none()
    if row is None:
        raise not_found()
    publication = ctx.db.get_one(Publication, row.publication_id)
    return row, publication, reach.find(ctx, publication.section_id)


def card(ctx: Context, report_card_id: UUID) -> Any:
    row, _, section = find_card(ctx, report_card_id)
    visible = students.named(ctx, section, [row.student_id])
    if not visible or not whole(ctx, row.student_id, [section.id]):
        raise not_found()
    return _described(ctx, [row])[0]


# Result sheets


def _subjects(
    cards: list[ReportCard], decimals: int, shown: set[UUID] | None
) -> list[dict[str, Any]]:
    """Averages and counts of each subject, from the figures on the cards."""
    found: dict[str, dict[str, Any]] = {}
    for one in cards:
        for subject in one.content["subjects"]:
            id_ = subject["class_subject_id"]
            if shown is not None and UUID(id_) not in shown:
                continue
            row = found.setdefault(id_, {"name": subject["name"], "rows": []})
            if subject["percent"] is not None:
                row["rows"].append(subject)
    result = []
    for id_, row in found.items():
        # The best first, so that the grades are counted in their order too.
        rows = sorted(row["rows"], key=lambda r: -r["percent"])
        units = [round(r["percent"] * 10**decimals) for r in rows]
        # One more decimal than the figures themselves, rounded half up.
        average = (sum(units) * 20 + len(units)) // (2 * len(units)) if units else None
        result.append(
            {
                "class_subject_id": id_,
                "name": row["name"],
                "average": figure(average, decimals + 1),
                "highest": figure(max(units), decimals) if units else None,
                "lowest": figure(min(units), decimals) if units else None,
                "passed": sum(bool(r["passed"]) for r in rows),
                "grades": dict(Counter(r["grade"] for r in rows if r["grade"])),
            }
        )
    return result


def _sheet(ctx: Context, section_id: UUID, kind: str, period_id: UUID) -> dict[str, Any]:
    section, shown = reach.results_section(ctx, section_id)
    publication = _publication(ctx, section, kind, period_id)
    cards = _cards(ctx, section, kind, period_id)
    return {
        "publication": {**publishing.described(ctx, publication), "students": len(cards)},
        "subjects": _subjects(cards, publication.rules["decimals"], shown),
        "students": _described(ctx, cards, shown),
    }


def sheet(ctx: Context, section_id: UUID, kind: str, period_id: UUID) -> Any:
    return _sheet(ctx, section_id, kind, period_id)


RESULTS = {True: "Passed", False: "Not passed", None: ""}


def download_sheet(ctx: Context, section_id: UUID, kind: str, period_id: UUID) -> bytes:
    section = reach.whole_section(ctx, section_id)
    scope = access.campus(section.school_id, section.campus_id)
    for code in ("result.export", "result.view_all"):
        access.require(ctx.grants, code, scope)
    ctx.require_confirmation()
    found = _sheet(ctx, section_id, kind, period_id)
    subjects = found["subjects"]
    headings = ["Roll number", "Name", "Admission number"]
    for x in subjects:
        headings += [f"{x['name']} %", f"{x['name']} grade"]
    headings += ["Total %", "Grade", "Result"]
    ranked = any(r["content"]["rank"] for r in found["students"])
    headings += ["Rank"] * ranked
    table: list[list[Any]] = []
    for r in found["students"]:
        content = r["content"]
        own = {x["class_subject_id"]: x for x in content["subjects"]}
        line = [content["roll_number"], content["full_name"], content["admission_number"]]
        for x in subjects:
            one = own.get(x["class_subject_id"], {})
            line += [one.get("percent"), one.get("grade")]
        line += [content["percent"], content["grade"], RESULTS[content["passed"]]]
        table.append(line + [content["rank"]] * ranked)
    for label, name in (("Average", "average"), ("Highest", "highest"), ("Lowest", "lowest")):
        line = [None, label, None]
        for x in subjects:
            line += [x[name], None]
        table.append(line)
    period = found["publication"]["period_name"]
    notes = [
        [f"{section.label}, {period}, {section.year.name}"],
        ["The figures are those of the latest report cards."],
    ]
    publishing.record(ctx, "result.downloaded", section, period=period, rows=len(found["students"]))
    return spreadsheet.write("Results", headings, table, ("Notes", notes))
