"""Tests and interviews, for classes 9 and above only (Story 7, FR-021 to FR-024).

The database refuses a step of a class 1 to 8; there is no setting that changes it.
"""

from collections.abc import Collection
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import delete, func, select

from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.admissions import forms, reach
from erp.modules.admissions import schemas as s
from erp.modules.admissions.models import (
    AdmissionRound,
    Application,
    RoundClass,
    SelectionStep,
    StepPlace,
)
from erp.modules.audit.public import Event

CANDIDATES = ("received", "waiting_list")
FIELDS = ("kind", "on", "starts_at", "place", "bring", "places")


def _class(ctx: Context, round_class_id: UUID | None) -> tuple[RoundClass, AdmissionRound]:
    query = select(RoundClass).where(RoundClass.id == round_class_id)
    asked = ctx.db.scalars(query).one_or_none()
    if asked is None:
        raise not_found()
    return asked, ctx.db.get_one(AdmissionRound, asked.round_id)


def _seen(ctx: Context, round_: AdmissionRound, code: str) -> None:
    reach.view(ctx, round_.school_id)
    if not reach.sees_campus(ctx, code, round_.school_id, round_.campus_id):
        raise not_found()


def _step(ctx: Context, step_id: UUID, *, lock: bool = False) -> SelectionStep:
    query = select(SelectionStep).where(SelectionStep.id == step_id)
    if lock:
        query = query.with_for_update()
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    return row


def _given(ctx: Context, step_ids: Collection[UUID]) -> dict[UUID, int]:
    query = (
        select(StepPlace.step_id, func.count())
        .where(StepPlace.step_id.in_(step_ids))
        .group_by(StepPlace.step_id)
    )
    return {i: n for i, n in ctx.db.execute(query)}


def _out(row: SelectionStep, given: int) -> dict[str, Any]:
    return {f: getattr(row, f) for f in ("id", "version", *FIELDS)} | {"given": given}


def _record(
    ctx: Context, action: str, round_: AdmissionRound, entity: UUID, old: Any, new: Any
) -> None:
    ctx.record(
        Event(
            action, "success", "selection_step", entity, round_.school_id, round_.campus_id,
            old=old, new=new,
        )
    )  # fmt: skip


def listing(ctx: Context, round_class_id: UUID) -> list[dict[str, Any]]:
    _, round_ = _class(ctx, round_class_id)
    _seen(ctx, round_, "admission.view")
    query = select(SelectionStep).where(SelectionStep.round_class_id == round_class_id)
    rows = list(ctx.db.scalars(query.order_by(SelectionStep.on, SelectionStep.starts_at)))
    given = _given(ctx, [r.id for r in rows])
    return [_out(r, given.get(r.id, 0)) for r in rows]


def save(ctx: Context, round_class_id: UUID, body: s.StepSave) -> dict[str, Any]:
    asked, round_ = _class(ctx, round_class_id)
    _seen(ctx, round_, "admission.view")
    reach.change_campus(ctx, round_.school_id, round_.campus_id, "admission.handle")
    if asked.young:
        raise conflict("screening_forbidden")
    if not asked.steps_on:
        raise conflict("steps_off")
    values = body.model_dump(include=set(FIELDS))
    if body.id is None:
        if body.version != 0:
            raise conflict("changed")
        row = SelectionStep(
            id=uuid7(),
            organization_id=ctx.organization.id,
            round_class_id=asked.id,
            **values,
        )
        ctx.db.add(row)
        old, given = None, 0
    else:
        row = _step(ctx, body.id, lock=True)
        if row.round_class_id != asked.id:
            raise not_found()
        if row.version != body.version:
            raise conflict("changed")
        old = {f: str(getattr(row, f)) for f in FIELDS}
        given = _given(ctx, [row.id]).get(row.id, 0)
        if body.places < given:
            raise conflict("step_full")
        for key, value in values.items():
            setattr(row, key, value)
        row.version += 1
    ctx.db.flush()
    new = {f: str(getattr(row, f)) for f in FIELDS}
    _record(ctx, "selection_step.saved", round_, row.id, old, new)
    return _out(row, given)


def give(ctx: Context, step_id: UUID, application_ids: list[UUID]) -> dict[str, Any]:
    """A time for each. Whoever had another time of the same kind moves to this one."""
    row = _step(ctx, step_id, lock=True)
    _, round_ = _class(ctx, row.round_class_id)
    _seen(ctx, round_, "admission.view")
    reach.change_campus(ctx, round_.school_id, round_.campus_id, "admission.handle")
    query = select(Application.id).where(
        Application.id.in_(application_ids),
        Application.round_class_id == row.round_class_id,
        Application.status.in_(CANDIDATES),
        Application.scrubbed_at.is_(None),
    )
    if len(list(ctx.db.scalars(query))) != len(application_ids):
        raise invalid("application_ids", "unknown")
    here = set(ctx.db.scalars(select(StepPlace.application_id).where(StepPlace.step_id == row.id)))
    new = [i for i in application_ids if i not in here]
    if len(here) + len(new) > row.places:
        raise conflict("step_full")
    same_kind = select(SelectionStep.id).where(
        SelectionStep.round_class_id == row.round_class_id,
        SelectionStep.kind == row.kind,
        SelectionStep.id != row.id,
    )
    # A result that was recorded stays with the time at which it was reached.
    ctx.db.execute(
        delete(StepPlace).where(
            StepPlace.step_id.in_(same_kind),
            StepPlace.application_id.in_(new),
            StepPlace.recorded_by.is_(None),
        )
    )
    for application_id in new:
        ctx.db.add(
            StepPlace(
                organization_id=ctx.organization.id,
                step_id=row.id,
                application_id=application_id,
            )
        )
    ctx.db.flush()
    _record(ctx, "selection_step.given", round_, row.id, None, {"applications": len(new)})
    return _out(row, len(here) + len(new))


def _result(place: StepPlace, row: Application) -> dict[str, Any]:
    return {
        "application_id": row.id,
        "number": row.number,
        "full_name": row.full_name,
        "marks": place.marks,
        "remark": place.remark,
        "absent": place.absent,
        "version": place.version,
    }


def results(ctx: Context, step_id: UUID) -> list[dict[str, Any]]:
    row = _step(ctx, step_id)
    _, round_ = _class(ctx, row.round_class_id)
    _seen(ctx, round_, "admission.result")
    query = (
        select(StepPlace, Application)
        .join(Application, Application.id == StepPlace.application_id)
        .where(StepPlace.step_id == row.id, Application.scrubbed_at.is_(None))
        .order_by(Application.number)
    )
    return [_result(place, application) for place, application in ctx.db.execute(query)]


def save_result(
    ctx: Context, step_id: UUID, application_id: UUID, body: s.ResultSave
) -> dict[str, Any]:
    step = _step(ctx, step_id)
    _, round_ = _class(ctx, step.round_class_id)
    _seen(ctx, round_, "admission.result")
    reach.change_campus(ctx, round_.school_id, round_.campus_id, "admission.result")
    query = select(StepPlace).where(
        StepPlace.step_id == step.id, StepPlace.application_id == application_id
    )
    place = ctx.db.scalars(query.with_for_update()).one_or_none()
    if place is None:
        raise not_found()
    if step.on > forms.today(ctx):
        raise conflict("not_held_yet")
    if place.version != body.version:
        raise conflict("changed")
    if body.absent and body.marks is not None:
        raise invalid("marks", "not_with_absent")
    if not body.absent and body.marks is None and not body.remark:
        raise invalid("marks", "required")
    old = None
    if place.recorded_by:
        if not body.reason:
            raise conflict("reason_required")
        old = {"marks": place.marks, "remark": place.remark, "absent": place.absent}
    place.marks, place.remark, place.absent = body.marks, body.remark, body.absent
    place.recorded_by = ctx.user.id
    place.version += 1
    ctx.db.flush()
    new = {"marks": body.marks, "remark": body.remark, "absent": body.absent, "reason": body.reason}
    _record(ctx, "selection_result.recorded", round_, step.id, old, new)
    return _result(place, ctx.db.get_one(Application, application_id))


def of_family(ctx: Context, application_id: UUID) -> list[dict[str, Any]]:
    """When and where to come. Results are not shown to families (FR-022)."""
    query = (
        select(SelectionStep)
        .join(StepPlace, StepPlace.step_id == SelectionStep.id)
        .where(StepPlace.application_id == application_id)
        .order_by(SelectionStep.on, SelectionStep.starts_at)
    )
    fields = ("kind", "on", "starts_at", "place", "bring")
    return [{f: getattr(r, f) for f in fields} for r in ctx.db.scalars(query)]


def summary(ctx: Context, application_ids: Collection[UUID]) -> dict[UUID, str]:
    """The result of each applicant in a few words, to sort by: marks, or absent."""
    query = (
        select(StepPlace, SelectionStep.kind, SelectionStep.on)
        .join(SelectionStep, SelectionStep.id == StepPlace.step_id)
        .where(StepPlace.application_id.in_(application_ids), StepPlace.recorded_by.is_not(None))
        .order_by(SelectionStep.kind.desc(), SelectionStep.on)
    )
    found: dict[UUID, list[str]] = {}
    for place, _kind, _on in ctx.db.execute(query):
        if place.absent:
            text = "absent"
        elif place.marks is not None:
            text = f"{place.marks / 100:g}"
        else:
            text = place.remark or ""
        found.setdefault(place.application_id, []).append(text)
    return {i: ", ".join(v) for i, v in found.items()}
