"""Tests and interviews. See contracts/openapi.yaml."""

from uuid import UUID

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.admissions import schemas as s
from erp.modules.admissions import steps

router = secure_router("Steps")
STEPS = "/admission-classes/{round_class_id}/steps"


@router.get(
    STEPS,
    operation_id="listSteps",
    openapi_extra=allow("admission.view"),
    response_model=list[s.Step],
)
def list_steps(ctx: Ctx, round_class_id: UUID) -> object:
    """Tests and interviews of a class."""
    return steps.listing(ctx, round_class_id)


@router.put(
    STEPS,
    operation_id="saveStep",
    openapi_extra=allow("admission.handle"),
    response_model=s.Step,
)
def save_step(ctx: Ctx, round_class_id: UUID, body: s.StepSave) -> object:
    """Plan a test or interview, or change it."""
    return steps.save(ctx, round_class_id, body)


@router.post(
    "/admission-steps/{step_id}/places",
    operation_id="givePlaces",
    openapi_extra=allow("admission.handle"),
    response_model=s.Step,
)
def give_places(ctx: Ctx, step_id: UUID, body: s.StepPlaces) -> object:
    """Give applicants this time."""
    return steps.give(ctx, step_id, body.application_ids)


@router.get(
    "/admission-steps/{step_id}/results",
    operation_id="listResults",
    openapi_extra=allow("admission.result"),
    response_model=list[s.Result],
)
def list_results(ctx: Ctx, step_id: UUID) -> object:
    """Who was given this time, with results."""
    return steps.results(ctx, step_id)


@router.put(
    "/admission-steps/{step_id}/results/{application_id}",
    operation_id="saveResult",
    openapi_extra=allow("admission.result"),
    response_model=s.Result,
)
def save_result(ctx: Ctx, step_id: UUID, application_id: UUID, body: s.ResultSave) -> object:
    """Record a result. A change needs a reason."""
    return steps.save_result(ctx, step_id, application_id, body)
