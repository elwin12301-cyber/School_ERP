"""Boards, classes and subjects that a school's campuses share (Stories 2 and 3).

A year keeps its own copy of these names. A change reaches planned and current years, and leaves
closed and reopened ones as they were (research R1).
"""

import json
from collections.abc import Mapping, Sequence
from functools import lru_cache
from pathlib import Path
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import delete, func, select, update

from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import rules
from erp.modules.academics.models import (
    AcademicYear,
    ClassSubject,
    Combination,
    SchoolBoard,
    SchoolClass,
    Section,
    Subject,
    YearClass,
)
from erp.modules.academics.scope import change_school, check_version, view_school
from erp.modules.audit.public import Event, changes


@lru_cache
def suggestions() -> Any:
    """Common names. They are not official lists (FR-008)."""
    return json.loads(Path(__file__).with_name("suggestions.json").read_text("utf-8"))


def _event(
    ctx: Context, action: str, school_id: UUID, target_id: UUID | None, old: Any, new: Any
) -> None:
    kind = action.partition(".")[0]
    ctx.record(Event(action, "success", kind, target_id, school_id, old=old, new=new))


def _school_item[T: SchoolBoard | SchoolClass | Subject](
    ctx: Context, table: type[T], id_: UUID
) -> T:
    """An item named in the address, ready to change."""

    def find() -> T | None:
        return ctx.db.scalars(select(table).where(table.id == id_)).one_or_none()

    row = find()
    if row is None:
        raise not_found()
    change_school(ctx, row.school_id)
    row = find()
    if row is None:  # deleted while this request waited
        raise not_found()
    return row


def _open_years(school_id: UUID) -> Any:
    return select(AcademicYear.id).where(
        AcademicYear.school_id == school_id, AcademicYear.status.in_(rules.FOLLOWS_NAMES)
    )


def carry_names(ctx: Context, school_id: UUID) -> None:
    """Bring today's names and order into the years that follow them."""
    ctx.db.flush()
    ctx.db.execute(
        update(YearClass)
        .where(
            YearClass.year_id.in_(_open_years(school_id)),
            SchoolClass.id == YearClass.class_id,
            SchoolBoard.id == SchoolClass.board_id,
        )
        .values(
            class_name=SchoolClass.name,
            board_name=SchoolBoard.name,
            position=SchoolClass.position,
        )
        .execution_options(synchronize_session=False)
    )
    ctx.db.execute(
        update(ClassSubject)
        .where(
            ClassSubject.year_class_id == YearClass.id,
            YearClass.year_id.in_(_open_years(school_id)),
            Subject.id == ClassSubject.subject_id,
        )
        .values(subject_name=Subject.name, subject_code=Subject.code)
        .execution_options(synchronize_session=False)
    )


# Boards


def boards(ctx: Context, school_id: UUID) -> list[SchoolBoard]:
    view_school(ctx, school_id)
    query = select(SchoolBoard).where(SchoolBoard.school_id == school_id)
    return list(ctx.db.scalars(query.order_by(SchoolBoard.created_at, SchoolBoard.id)))


def add_board(ctx: Context, school_id: UUID, name: str, key: str | None) -> SchoolBoard:
    change_school(ctx, school_id)
    if key is not None and key not in {b["key"] for b in suggestions()["boards"]}:
        raise invalid("board_key", "unknown")
    board = SchoolBoard(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=school_id,
        name=name,
        board_key=key,
        version=1,
    )
    ctx.db.add(board)
    ctx.db.flush()
    _event(ctx, "board.created", school_id, board.id, None, {"name": name})
    return board


def rename_board(ctx: Context, board_id: UUID, version: int, name: str) -> SchoolBoard:
    board = _school_item(ctx, SchoolBoard, board_id)
    check_version(board, version)
    old = {"name": board.name}
    board.name = name
    carry_names(ctx, board.school_id)
    if old["name"] != name:
        _event(ctx, "board.updated", board.school_id, board.id, old, {"name": name})
    return board


def remove_board(ctx: Context, board_id: UUID) -> None:
    board = _school_item(ctx, SchoolBoard, board_id)
    ctx.db.delete(board)
    ctx.db.flush()  # refused by the database while a class uses it
    _event(ctx, "board.deleted", board.school_id, board.id, {"name": board.name}, None)


# Classes


def _board_names(ctx: Context, school_id: UUID) -> dict[UUID, str]:
    return {b.id: b.name for b in boards(ctx, school_id)}


def _describe_class(row: SchoolClass, board_name: str) -> dict[str, Any]:
    fields = ("id", "school_id", "board_id", "name", "position", "status", "version")
    return {**{f: getattr(row, f) for f in fields}, "board_name": board_name}


def _class_values(row: SchoolClass, board_name: str) -> dict[str, Any]:
    return {
        "name": row.name,
        "board": board_name,
        "position": row.position,
        "status": row.status,
    }


def _classes(ctx: Context, school_id: UUID) -> list[SchoolClass]:
    query = select(SchoolClass).where(SchoolClass.school_id == school_id)
    return list(ctx.db.scalars(query.order_by(SchoolClass.position, SchoolClass.id)))


def classes(ctx: Context, school_id: UUID) -> list[Any]:
    names = _board_names(ctx, school_id)
    return [_describe_class(c, names[c.board_id]) for c in _classes(ctx, school_id)]


def add_classes(
    ctx: Context, school_id: UUID, names: Sequence[str], board_id: UUID | None
) -> list[Any]:
    change_school(ctx, school_id)
    known = _board_names(ctx, school_id)
    if board_id is None:
        # A school with one board is never asked to choose it (FR-007).
        if len(known) != 1:
            raise invalid("board_id", "required")
        board_id = next(iter(known))
    if board_id not in known:
        raise invalid("board_id", "unknown")
    last = ctx.db.scalar(
        select(func.max(SchoolClass.position)).where(SchoolClass.school_id == school_id)
    )
    added = []
    for position, name in enumerate(names, (last or 0) + 1):
        row = SchoolClass(
            id=uuid7(),
            organization_id=ctx.organization.id,
            school_id=school_id,
            board_id=board_id,
            name=name,
            position=position,
            status="active",
            version=1,
        )
        ctx.db.add(row)
        ctx.db.flush()
        values = _class_values(row, known[board_id])
        _event(ctx, "class.created", school_id, row.id, None, values)
        added.append(_describe_class(row, known[board_id]))
    return added


def order_classes(ctx: Context, school_id: UUID, class_ids: Sequence[UUID]) -> list[Any]:
    change_school(ctx, school_id)
    rows = {c.id: c for c in _classes(ctx, school_id)}
    if len(class_ids) != len(rows) or set(class_ids) != rows.keys():
        raise conflict("changed")  # classes were added or deleted since the list was shown
    before = [c.name for c in rows.values()]
    for position, id_ in enumerate(class_ids, 1):
        rows[id_].position = position
    carry_names(ctx, school_id)
    after = [rows[i].name for i in class_ids]
    _event(ctx, "class.reordered", school_id, None, {"classes": before}, {"classes": after})
    return classes(ctx, school_id)


def _has_used_sections(ctx: Context, class_id: UUID) -> bool:
    query = (
        select(Section.id)
        .join(YearClass, YearClass.id == Section.year_class_id)
        .join(AcademicYear, AcademicYear.id == YearClass.year_id)
        .where(YearClass.class_id == class_id, AcademicYear.status != "planned")
        .limit(1)
    )
    return ctx.db.scalar(query) is not None


def update_class(ctx: Context, class_id: UUID, version: int, values: Mapping[str, Any]) -> Any:
    row = _school_item(ctx, SchoolClass, class_id)
    check_version(row, version)
    names = _board_names(ctx, row.school_id)
    before = _class_values(row, names[row.board_id])
    board_id = values.get("board_id", row.board_id)
    if board_id not in names:
        raise invalid("board_id", "unknown")
    if board_id != row.board_id and _has_used_sections(ctx, row.id):
        raise conflict("board_locked")
    for key, value in values.items():
        setattr(row, key, value)
    carry_names(ctx, row.school_id)
    old, new = changes(before, _class_values(row, names[board_id]))
    if new:
        _event(ctx, "class.updated", row.school_id, row.id, old, new)
    return _describe_class(row, names[board_id])


def remove_class(ctx: Context, class_id: UUID) -> None:
    row = _school_item(ctx, SchoolClass, class_id)
    values = _class_values(row, _board_names(ctx, row.school_id)[row.board_id])
    # A class whose sections and subjects were all removed again is unused.
    ctx.db.execute(
        delete(YearClass).where(
            YearClass.class_id == row.id,
            YearClass.year_id.in_(_open_years(row.school_id)),
            *(
                ~select(table.year_class_id).where(table.year_class_id == YearClass.id).exists()
                for table in (Section, ClassSubject, Combination)
            ),
        )
    )
    ctx.db.delete(row)
    ctx.db.flush()  # refused by the database while a year uses it
    _event(ctx, "class.deleted", row.school_id, row.id, values, None)


# Subjects


def _subject_values(row: Subject) -> dict[str, Any]:
    return {"name": row.name, "reference": row.code, "status": row.status}


def subjects(ctx: Context, school_id: UUID) -> list[Subject]:
    view_school(ctx, school_id)
    query = select(Subject).where(Subject.school_id == school_id)
    return list(ctx.db.scalars(query.order_by(func.lower(Subject.name), Subject.id)))


def add_subjects(
    ctx: Context, school_id: UUID, wanted: Sequence[Mapping[str, Any]]
) -> list[Subject]:
    change_school(ctx, school_id)
    added = []
    for item in wanted:
        row = Subject(
            id=uuid7(),
            organization_id=ctx.organization.id,
            school_id=school_id,
            name=item["name"],
            code=item["code"],
            status="active",
            version=1,
        )
        ctx.db.add(row)
        ctx.db.flush()
        _event(ctx, "subject.created", school_id, row.id, None, _subject_values(row))
        added.append(row)
    return added


def update_subject(
    ctx: Context, subject_id: UUID, version: int, values: Mapping[str, Any]
) -> Subject:
    row = _school_item(ctx, Subject, subject_id)
    check_version(row, version)
    before = _subject_values(row)
    for key, value in values.items():
        setattr(row, key, value)
    carry_names(ctx, row.school_id)
    old, new = changes(before, _subject_values(row))
    if new:
        _event(ctx, "subject.updated", row.school_id, row.id, old, new)
    return row


def remove_subject(ctx: Context, subject_id: UUID) -> None:
    row = _school_item(ctx, Subject, subject_id)
    ctx.db.delete(row)
    ctx.db.flush()  # refused by the database while a class uses it
    _event(ctx, "subject.deleted", row.school_id, row.id, _subject_values(row), None)
