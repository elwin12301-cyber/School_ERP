"""Sections of each campus (Story 2)."""

from collections.abc import Mapping, Sequence
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import select

from erp.core.errors import conflict, invalid
from erp.core.request_context import Context
from erp.modules.academics import registry
from erp.modules.academics.class_setup import use_in_year
from erp.modules.academics.models import AcademicYear, Section, YearClass
from erp.modules.academics.scope import (
    change_campus,
    change_section,
    check_version,
    chosen_class,
    covers_campus,
    view_section,
    view_year,
)
from erp.modules.audit.public import Event, changes

DETAILS = ("name", "capacity", "medium", "room")


def describe(section: Section, year_class: YearClass) -> dict[str, Any]:
    return {
        "id": section.id,
        "year_id": year_class.year_id,
        "class_id": year_class.class_id,
        "class_name": year_class.class_name,
        "board_name": year_class.board_name,
        "campus_id": section.campus_id,
        **{f: getattr(section, f) for f in DETAILS},
        "status": section.status,
        "version": section.version,
    }


def _record(
    ctx: Context, action: str, section: Section, *, old: Any = None, new: Any = None
) -> None:
    ctx.record(
        Event(
            f"section.{action}",
            "success",
            "section",
            section.id,
            section.school_id,
            section.campus_id,
            old=old,
            new=new,
        )
    )


def _details(section: Section) -> dict[str, Any]:
    return {f: getattr(section, f) for f in (*DETAILS, "status")}


def listing(
    ctx: Context, year_id: UUID, campus_id: UUID | None, class_id: UUID | None
) -> list[Any]:
    year = view_year(ctx, year_id)
    query = (
        select(Section, YearClass)
        .join(YearClass, YearClass.id == Section.year_class_id)
        .where(YearClass.year_id == year.id)
        .order_by(
            YearClass.position,
            YearClass.class_name,
            YearClass.board_name,
            Section.campus_id,
            Section.name.nulls_first(),
        )
    )
    if campus_id:
        query = query.where(Section.campus_id == campus_id)
    if class_id:
        query = query.where(YearClass.class_id == class_id)
    return [
        describe(section, year_class)
        for section, year_class in ctx.db.execute(query)
        if covers_campus(ctx, "academic.view", year.school_id, section.campus_id)
    ]


def get(ctx: Context, section_id: UUID) -> Any:
    section, year_class, _ = view_section(ctx, section_id)
    return describe(section, year_class)


def _require_visible_campus(ctx: Context, year: AcademicYear, campus_id: UUID) -> None:
    belongs = ctx.grants.hierarchy.campus_schools.get(campus_id) == year.school_id
    if not belongs or not covers_campus(ctx, "academic.view", year.school_id, campus_id):
        raise invalid("campus_id", "unknown")


def new_section(
    ctx: Context, year_class: YearClass, campus_id: UUID, details: Mapping[str, Any]
) -> Section:
    return Section(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=year_class.school_id,
        year_class_id=year_class.id,
        campus_id=campus_id,
        status="active",
        version=1,
        **{f: details.get(f) for f in DETAILS},
    )


def add(
    ctx: Context,
    year_id: UUID,
    class_id: UUID,
    campus_id: UUID,
    wanted: Sequence[Mapping[str, Any]],
) -> list[Any]:
    """Add all the sections or none."""
    year = view_year(ctx, year_id)
    _require_visible_campus(ctx, year, campus_id)
    year, _ = change_campus(ctx, year, campus_id, "section.manage")
    item = chosen_class(ctx, year.school_id, class_id, "class_id")
    year_class = use_in_year(ctx, year, item)
    taken = set(
        ctx.db.scalars(
            select(Section.name).where(
                Section.year_class_id == year_class.id, Section.campus_id == campus_id
            )
        )
    )
    added = []
    for details in wanted:
        name = details.get("name")
        if name in taken:
            raise conflict("name_taken", **({"item": name} if name else {}))
        taken.add(name)
        section = new_section(ctx, year_class, campus_id, details)
        ctx.db.add(section)
        ctx.db.flush()
        new = {"year": year.name, "class": year_class.class_name, **_details(section)}
        _record(ctx, "created", section, new=new)
        added.append(describe(section, year_class))
    return added


def update(ctx: Context, section_id: UUID, version: int, values: Mapping[str, Any]) -> Any:
    section, year_class, _ = change_section(ctx, section_id, "section.manage")
    check_version(section, version)
    before = _details(section)
    if values.get("status") == "inactive" and section.status == "active":
        if students := registry.students_using(ctx, "section", section.id):
            raise conflict("in_use", students=str(students))
    for key, value in values.items():
        setattr(section, key, value)
    ctx.db.flush()
    old, new = changes(before, _details(section))
    if new:
        _record(ctx, "updated", section, old=old, new=new)
    return describe(section, year_class)


def remove(ctx: Context, section_id: UUID) -> None:
    section, year_class, year = change_section(ctx, section_id, "section.manage")
    old = {"year": year.name, "class": year_class.class_name, **_details(section)}
    ctx.db.delete(section)
    ctx.db.flush()  # refused by the database while a record uses it
    _record(ctx, "deleted", section, old=old)
