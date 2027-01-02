"""Setting up admissions. See contracts/openapi.yaml."""

from uuid import UUID

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.admissions import rounds
from erp.modules.admissions import schemas as s

router = secure_router("Admission setup")
SETTINGS = "/admissions/schools/{school_id}/settings"
NOTICE = "/admissions/schools/{school_id}/notice"
ROUNDS = "/admissions/schools/{school_id}/rounds"


@router.get(
    SETTINGS,
    operation_id="getAdmissionSettings",
    openapi_extra=allow("admission.view"),
    response_model=s.Settings,
)
def get_admission_settings(ctx: Ctx, school_id: UUID) -> object:
    """Whether the school takes applications, and how."""
    return rounds.view_settings(ctx, school_id)


@router.patch(
    SETTINGS,
    operation_id="saveAdmissionSettings",
    openapi_extra=allow("admission.setup"),
    response_model=s.Settings,
)
def save_admission_settings(ctx: Ctx, school_id: UUID, body: s.SettingsSave) -> object:
    """Change them."""
    return rounds.save_settings(ctx, school_id, body)


@router.get(
    NOTICE,
    operation_id="getAdmissionNotice",
    openapi_extra=allow("admission.view"),
    response_model=s.Notice,
)
def get_admission_notice(ctx: Ctx, school_id: UUID) -> object:
    """Privacy notice for applicants."""
    return rounds.view_notice(ctx, school_id)


@router.put(
    NOTICE,
    operation_id="saveAdmissionNotice",
    openapi_extra=allow("admission.setup"),
    response_model=s.Notice,
)
def save_admission_notice(ctx: Ctx, school_id: UUID, body: s.NoticeSave) -> object:
    """Write a new version."""
    return rounds.save_notice(ctx, school_id, body)


@router.get(
    ROUNDS,
    operation_id="listAdmissionRounds",
    openapi_extra=allow("admission.view"),
    response_model=list[s.Round],
)
def list_admission_rounds(ctx: Ctx, school_id: UUID) -> object:
    """Rounds of the school."""
    return rounds.list_rounds(ctx, school_id)


@router.post(
    ROUNDS,
    operation_id="createAdmissionRound",
    openapi_extra=allow("admission.setup"),
    status_code=201,
    response_model=s.Round,
)
def create_admission_round(ctx: Ctx, school_id: UUID, body: s.RoundCreate) -> object:
    """Add a round, which families do not see until it is opened."""
    return rounds.create_round(ctx, school_id, body)


@router.patch(
    "/admission-rounds/{round_id}",
    operation_id="updateAdmissionRound",
    openapi_extra=allow("admission.setup"),
    response_model=s.Round,
)
def update_admission_round(ctx: Ctx, round_id: UUID, body: s.RoundUpdate) -> object:
    """Change, open or close a round."""
    return rounds.update_round(ctx, round_id, body)


@router.delete(
    "/admission-rounds/{round_id}",
    operation_id="deleteAdmissionRound",
    openapi_extra=allow("admission.setup"),
    status_code=204,
)
def delete_admission_round(ctx: Ctx, round_id: UUID) -> None:
    """Delete a round that has no applications."""
    rounds.delete_round(ctx, round_id)


@router.put(
    "/admission-rounds/{round_id}/classes",
    operation_id="saveRoundClass",
    openapi_extra=allow("admission.setup"),
    response_model=s.RoundClass,
)
def save_round_class(ctx: Ctx, round_id: UUID, body: s.RoundClassSave) -> object:
    """Add a class to a round, or change what it asks."""
    return rounds.save_class(ctx, round_id, body)


@router.delete(
    "/admission-classes/{round_class_id}",
    operation_id="removeRoundClass",
    openapi_extra=allow("admission.setup"),
    status_code=204,
)
def remove_round_class(ctx: Ctx, round_class_id: UUID) -> None:
    """Remove a class nobody applied to."""
    rounds.remove_class(ctx, round_class_id)
