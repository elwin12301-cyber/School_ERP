"""Combinations and optional subjects of a student in one year (FR-013)."""

from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import delete, select

from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.students import places, visibility
from erp.modules.students import schemas as s
from erp.modules.students.models import ChosenSubject, Enrolment, SubjectChoice


def _find(ctx: Context, row: Enrolment) -> tuple[SubjectChoice | None, set[UUID]]:
    choice = ctx.db.scalars(
        select(SubjectChoice).where(
            SubjectChoice.student_id == row.student_id,
            SubjectChoice.year_class_id == row.year_class_id,
        )
    ).one_or_none()
    if choice is None:
        return None, set()
    chosen = select(ChosenSubject.class_subject_id).where(ChosenSubject.choice_id == choice.id)
    return choice, set(ctx.db.scalars(chosen))


def _names(
    offered: academics.SubjectsInfo, combination: UUID | None, chosen: set[UUID]
) -> list[str]:
    everything = dict([*offered.compulsory, *offered.optional])
    taken = {i for i, _ in offered.compulsory} | chosen
    if combination:
        taken |= offered.combination_subjects.get(combination, set())
    return sorted(everything[i] for i in taken if i in everything)


def _described(ctx: Context, row: Enrolment) -> dict[str, Any]:
    choice, chosen = _find(ctx, row)
    offered = academics.subjects(ctx, [row.year_class_id])[row.year_class_id]
    combination = choice.combination_id if choice else None
    return {
        "enrolment_id": row.id,
        "combination_id": combination,
        "class_subject_ids": sorted(chosen),
        "subjects": _names(offered, combination, chosen),
        "offered": {
            "combinations": [{"id": i, "name": n} for i, n in offered.combinations],
            "optional_subjects": [{"id": i, "name": n} for i, n in offered.optional],
        },
        "version": choice.version if choice else 0,
    }


def view(ctx: Context, enrolment_id: UUID) -> Any:
    row = ctx.db.scalars(select(Enrolment).where(Enrolment.id == enrolment_id)).one_or_none()
    if row is None:
        raise not_found()
    seen = visibility.see(ctx, row.student_id)
    known = ctx.grants.holds_in_school("student.view_personal", row.school_id)
    if not seen.personal or not known:
        raise not_found()
    return _described(ctx, row)


def save(ctx: Context, enrolment_id: UUID, body: s.ChoicesUpdate) -> Any:
    seen, row, section = places.change(ctx, enrolment_id)
    choice, before = _find(ctx, row)
    if (choice.version if choice else 0) != body.version:
        raise conflict("changed")
    offered = academics.subjects(ctx, [row.year_class_id])[row.year_class_id]
    earlier = choice.combination_id if choice else None
    names = dict(offered.combinations)
    if body.combination_id and body.combination_id not in {*names, earlier}:
        raise invalid("combination_id", "unknown")
    wanted = set(body.class_subject_ids)
    if not wanted <= {i for i, _ in offered.optional} | before:
        raise invalid("class_subject_ids", "unknown")
    if choice is None:
        choice = SubjectChoice(
            id=uuid7(),
            organization_id=ctx.organization.id,
            student_id=row.student_id,
            year_class_id=row.year_class_id,
            version=0,
        )
        ctx.db.add(choice)
    choice.combination_id = body.combination_id
    choice.version += 1
    ctx.db.flush()
    ctx.db.execute(delete(ChosenSubject).where(ChosenSubject.choice_id == choice.id))
    for subject_id in wanted:
        ctx.db.add(
            ChosenSubject(
                organization_id=ctx.organization.id,
                choice_id=choice.id,
                class_subject_id=subject_id,
                year_class_id=row.year_class_id,
            )
        )
    ctx.db.flush()
    if body.version == 0 or before != wanted or earlier != body.combination_id:
        place = {"year": section.year.name, "class": section.class_name}

        def values(combination: UUID | None, chosen: set[UUID]) -> dict[str, Any]:
            return {
                **place,
                "combination": names.get(combination) if combination else None,
                "subjects": _names(offered, combination, chosen),
            }

        old, new = values(earlier, before), values(body.combination_id, wanted)
        visibility.record(ctx, seen, "choices.updated", old=old, new=new)
    return _described(ctx, row)
