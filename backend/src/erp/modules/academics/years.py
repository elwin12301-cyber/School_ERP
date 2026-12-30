"""Academic years, their terms and their status (Story 1)."""

from collections.abc import Mapping, Sequence
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import delete, func, select

from erp.core.errors import conflict, invalid
from erp.core.request_context import Context
from erp.modules.academics import rules
from erp.modules.academics.catalogue import carry_names
from erp.modules.academics.models import (
    AcademicYear,
    ClassSubject,
    Combination,
    CombinationSubject,
    SchoolBoard,
    SchoolClass,
    Section,
    Subject,
    TeacherAssignment,
    Term,
    YearClass,
)
from erp.modules.academics.rules import Period
from erp.modules.academics.scope import (
    change_school,
    change_year,
    check_version,
    covers_campus,
    lock,
    require_active_school,
    today,
    view_school,
    view_year,
)
from erp.modules.access import public as access
from erp.modules.audit.public import Event, changes


def terms_of(ctx: Context, year_id: UUID) -> list[Term]:
    query = select(Term).where(Term.year_id == year_id).order_by(Term.starts_on)
    return list(ctx.db.scalars(query))


def describe(ctx: Context, year: AcademicYear, terms: Sequence[Term] | None = None) -> Any:
    terms = terms_of(ctx, year.id) if terms is None else terms
    now = today(ctx)
    return {
        "id": year.id,
        "school_id": year.school_id,
        "name": year.name,
        "starts_on": year.starts_on,
        "ends_on": year.ends_on,
        "status": year.status,
        "ended": year.ends_on < now,
        "current_term_id": rules.term_on([(t.id, t.starts_on, t.ends_on) for t in terms], now),
        "terms": terms,
        "version": year.version,
    }


def _values(year: AcademicYear, terms: Sequence[Term]) -> dict[str, Any]:
    return {
        "name": year.name,
        "starts_on": year.starts_on,
        "ends_on": year.ends_on,
        "status": year.status,
        "terms": [f"{t.name}: {t.starts_on} – {t.ends_on}" for t in terms],
    }


def record(
    ctx: Context, action: str, year: AcademicYear, *, old: Any = None, new: Any = None
) -> None:
    ctx.record(
        Event(
            f"academic_year.{action}",
            "success",
            "academic_year",
            year.id,
            year.school_id,
            old=old,
            new=new,
        )
    )


def listing(ctx: Context, school_id: UUID) -> list[Any]:
    view_school(ctx, school_id)
    years = ctx.db.scalars(
        select(AcademicYear)
        .where(AcademicYear.school_id == school_id)
        .order_by(AcademicYear.starts_on.desc())
    ).all()
    terms: dict[UUID, list[Term]] = {y.id: [] for y in years}
    for term in ctx.db.scalars(
        select(Term).where(Term.year_id.in_(terms)).order_by(Term.starts_on)
    ):
        terms[term.year_id].append(term)
    return [describe(ctx, y, terms[y.id]) for y in years]


def get(ctx: Context, year_id: UUID) -> Any:
    return describe(ctx, view_year(ctx, year_id))


def _check_dates(ctx: Context, school_id: UUID, period: Period, own: UUID | None = None) -> None:
    rules.check_year(period.starts_on, period.ends_on)
    others = ctx.db.scalars(
        select(AcademicYear)
        .where(AcademicYear.school_id == school_id, AcademicYear.id != own)
        .order_by(AcademicYear.starts_on)
    )
    rules.check_no_overlap(period, [Period(o.name, o.starts_on, o.ends_on) for o in others])


def add(
    ctx: Context, school_id: UUID, values: Mapping[str, Any], terms: Sequence[Mapping[str, Any]]
) -> AcademicYear:
    """Create a planned year. The caller holds the lock of the school and records the event."""
    period = Period(values["name"], values["starts_on"], values["ends_on"])
    _check_dates(ctx, school_id, period)
    rules.check_terms(
        period.starts_on,
        period.ends_on,
        [Period(t["name"], t["starts_on"], t["ends_on"]) for t in terms],
    )
    year = AcademicYear(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=school_id,
        name=period.name,
        starts_on=period.starts_on,
        ends_on=period.ends_on,
        status="planned",
        version=1,
    )
    ctx.db.add(year)
    ctx.db.flush()
    for term in terms:
        ctx.db.add(_new_term(ctx, year.id, term))
    ctx.db.flush()
    return year


def _new_term(ctx: Context, year_id: UUID, term: Mapping[str, Any]) -> Term:
    return Term(
        id=uuid7(),
        organization_id=ctx.organization.id,
        year_id=year_id,
        name=term["name"],
        starts_on=term["starts_on"],
        ends_on=term["ends_on"],
    )


def create(
    ctx: Context, school_id: UUID, values: Mapping[str, Any], terms: Sequence[Mapping[str, Any]]
) -> Any:
    change_school(ctx, school_id)
    year = add(ctx, school_id, values, terms)
    saved = terms_of(ctx, year.id)
    record(ctx, "created", year, new=_values(year, saved))
    return describe(ctx, year, saved)


def update(
    ctx: Context,
    year_id: UUID,
    version: int,
    values: Mapping[str, Any],
    terms: Sequence[Mapping[str, Any]] | None,
) -> Any:
    year = change_year(ctx, year_id)
    check_version(year, version)
    saved = terms_of(ctx, year.id)
    before = _values(year, saved)
    for key, value in values.items():
        setattr(year, key, value)
    with ctx.db.no_autoflush:
        _check_dates(ctx, year.school_id, Period(year.name, year.starts_on, year.ends_on), year.id)
        if terms is None:
            wanted = [Period(t.name, t.starts_on, t.ends_on) for t in saved]
        else:
            wanted = [Period(t["name"], t["starts_on"], t["ends_on"]) for t in terms]
        rules.check_terms(year.starts_on, year.ends_on, wanted)
        _check_assignments(ctx, year)
    if terms is not None:
        _save_terms(ctx, year.id, saved, terms)
        saved = terms_of(ctx, year.id)
    ctx.db.flush()
    old, new = changes(before, _values(year, saved))
    if new:
        record(ctx, "updated", year, old=old, new=new)
    return describe(ctx, year, saved)


def _save_terms(
    ctx: Context, year_id: UUID, saved: Sequence[Term], terms: Sequence[Mapping[str, Any]]
) -> None:
    """A term that keeps its id stays the same term, because later records refer to it."""
    known = {t.id: t for t in saved}
    kept = [t["id"] for t in terms if t.get("id")]
    if len(set(kept)) != len(kept) or not known.keys() >= set(kept):
        raise invalid("terms", "unknown")
    for term in saved:
        if term.id not in kept:
            ctx.db.delete(term)
    for change in terms:
        if change.get("id"):
            for key in ("name", "starts_on", "ends_on"):
                setattr(known[change["id"]], key, change[key])
        else:
            ctx.db.add(_new_term(ctx, year_id, change))
    ctx.db.flush()


def _check_assignments(ctx: Context, year: AcademicYear) -> None:
    first, last_start, last_end = ctx.db.execute(
        select(
            func.min(TeacherAssignment.starts_on),
            func.max(TeacherAssignment.starts_on),
            func.max(TeacherAssignment.ends_on),
        ).where(TeacherAssignment.year_class_id.in_(_year_classes(year.id)))
    ).one()
    if first and first < year.starts_on:
        raise invalid("starts_on", "assignments_outside")
    if last_start and max(last_start, last_end or last_start) > year.ends_on:
        raise invalid("ends_on", "assignments_outside")


def _year_classes(year_id: UUID) -> Any:
    return select(YearClass.id).where(YearClass.year_id == year_id)


def remove(ctx: Context, year_id: UUID) -> None:
    year = change_year(ctx, year_id, "delete")
    old = _values(year, terms_of(ctx, year.id))
    for table in (
        TeacherAssignment,
        Section,
        CombinationSubject,
        Combination,
        ClassSubject,
    ):
        ctx.db.execute(delete(table).where(table.year_class_id.in_(_year_classes(year.id))))
    ctx.db.execute(delete(YearClass).where(YearClass.year_id == year.id))
    ctx.db.execute(delete(Term).where(Term.year_id == year.id))
    ctx.db.execute(delete(AcademicYear).where(AcademicYear.id == year.id))
    record(ctx, "deleted", year, old=old)


def _set_status(ctx: Context, year: AcademicYear, status: str) -> None:
    year.status = status
    ctx.db.flush()


def make_current(ctx: Context, year_id: UUID, version: int, closes: UUID | None) -> Any:
    """Refused unless the person was told exactly which year this closes (FR-004)."""
    year = change_year(ctx, year_id, "make_current")
    check_version(year, version)
    earlier = ctx.db.scalars(
        select(AcademicYear).where(
            AcademicYear.school_id == year.school_id, AcademicYear.status == "current"
        )
    ).one_or_none()
    if (earlier.id if earlier else None) != closes:
        raise conflict("changed")
    if earlier:
        earlier.version += 1
        _set_status(ctx, earlier, "closed")
        record(
            ctx,
            "closed",
            earlier,
            old={"status": "current"},
            new={"name": earlier.name, "status": "closed"},
        )
    old = {"status": year.status}
    _set_status(ctx, year, "current")
    carry_names(ctx, year.school_id)  # a reopened year may still have earlier names
    record(ctx, "made_current", year, old=old, new={"name": year.name, "status": "current"})
    return describe(ctx, year)


def _reopen_or_close(ctx: Context, year_id: UUID, change: str, status: str, reason: Any) -> Any:
    year = view_year(ctx, year_id)
    access.require(ctx.grants, "academic.reopen", access.ORGANIZATION)
    require_active_school(ctx, year.school_id)
    lock(ctx, year.school_id)
    year = view_year(ctx, year_id)
    rules.check_status(change, year.status)
    old = {"status": year.status}
    year.version += 1
    _set_status(ctx, year, status)
    new = {"name": year.name, "status": status, **({"reason": reason} if reason else {})}
    record(ctx, status, year, old=old, new=new)
    return describe(ctx, year)


def reopen(ctx: Context, year_id: UUID, reason: str) -> Any:
    return _reopen_or_close(ctx, year_id, "reopen", "reopened", reason)


def close(ctx: Context, year_id: UUID) -> Any:
    return _reopen_or_close(ctx, year_id, "close", "closed", None)


def progress(ctx: Context, year_id: UUID) -> dict[str, int | None]:
    """What is set up. Sections are counted only at the campuses that the person may see."""
    year = view_year(ctx, year_id)
    db, school_id = ctx.db, year.school_id

    def count(table: Any, *rules_: Any) -> int:
        query = select(func.count()).select_from(table).where(table.school_id == school_id)
        return db.scalar(query.where(*rules_)) or 0

    used = dict(
        db.execute(select(YearClass.id, YearClass.class_id).where(YearClass.year_id == year.id))
        .tuples()
        .all()
    )
    classes = set(used.values())
    if year.status in rules.FOLLOWS_NAMES:
        classes |= set(
            db.scalars(
                select(SchoolClass.id).where(
                    SchoolClass.school_id == school_id, SchoolClass.status == "active"
                )
            )
        )
    sections = [
        used[year_class_id]
        for year_class_id, campus_id in db.execute(
            select(Section.year_class_id, Section.campus_id).where(
                Section.year_class_id.in_(used), Section.status == "active"
            )
        )
        if covers_campus(ctx, "academic.view", school_id, campus_id)
    ]
    taught = {
        used[i]
        for i in db.scalars(
            select(ClassSubject.year_class_id).where(
                ClassSubject.year_class_id.in_(used), ClassSubject.status == "active"
            )
        )
    }
    return {
        "boards": count(SchoolBoard),
        "classes": len(classes),
        "subjects": count(Subject, Subject.status == "active"),
        "sections": len(sections),
        "classes_without_sections": len(classes - set(sections)),
        "classes_without_subjects": len(classes - taught),
        "sections_without_class_teacher": None,
        "subjects_without_teacher": None,
    }
