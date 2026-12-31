"""Setting up and charging fees. See contracts/openapi.yaml."""

from typing import Annotated
from uuid import UUID

from fastapi import Header

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.fees import charging, setup
from erp.modules.fees import schemas as s

router = secure_router("Setup")
Key = Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=100)]


@router.get(
    "/schools/{school_id}/fee-settings",
    operation_id="getFeeSettings",
    openapi_extra=allow("fee.view"),
    response_model=s.FeeSettingsOut,
)
def get_fee_settings(ctx: Ctx, school_id: UUID) -> object:
    """Receipts, returned cheques and late fees."""
    return setup.view_settings(ctx, school_id)


@router.patch(
    "/schools/{school_id}/fee-settings",
    operation_id="updateFeeSettings",
    openapi_extra=allow("fee.settings"),
    response_model=s.FeeSettingsOut,
)
def update_fee_settings(ctx: Ctx, school_id: UUID, body: s.FeeSettingsUpdate) -> object:
    """Change them."""
    return setup.update_settings(ctx, school_id, body)


@router.get(
    "/schools/{school_id}/fee-heads",
    operation_id="listFeeHeads",
    openapi_extra=allow("fee.view"),
    response_model=list[s.FeeHeadOut],
)
def list_fee_heads(ctx: Ctx, school_id: UUID) -> object:
    """Kinds of fees."""
    return setup.heads(ctx, school_id)


@router.post(
    "/schools/{school_id}/fee-heads",
    operation_id="createFeeHead",
    openapi_extra=allow("fee.settings"),
    status_code=201,
    response_model=s.FeeHeadOut,
)
def create_fee_head(ctx: Ctx, school_id: UUID, body: s.FeeHeadCreate) -> object:
    """Add a kind of fee."""
    return setup.add_head(ctx, school_id, body)


@router.patch(
    "/fee-heads/{fee_head_id}",
    operation_id="updateFeeHead",
    openapi_extra=allow("fee.settings"),
    response_model=s.FeeHeadOut,
)
def update_fee_head(ctx: Ctx, fee_head_id: UUID, body: s.FeeHeadUpdate) -> object:
    """Rename, or stop using it."""
    return setup.update_head(ctx, fee_head_id, body)


@router.get(
    "/academic-years/{year_id}/fee-plan",
    operation_id="getFeePlan",
    openapi_extra=allow("fee.view"),
    response_model=s.FeePlanOut,
)
def get_fee_plan(ctx: Ctx, year_id: UUID) -> object:
    """Instalments and amounts of each class."""
    return setup.view_plan(ctx, year_id)


@router.put(
    "/academic-years/{year_id}/fee-plan/instalments",
    operation_id="setInstalments",
    openapi_extra=allow("fee.settings"),
    response_model=s.FeePlanOut,
)
def set_instalments(ctx: Ctx, year_id: UUID, body: s.InstalmentsUpdate) -> object:
    """Set the instalments and due dates."""
    return setup.set_instalments(ctx, year_id, body)


@router.put(
    "/academic-years/{year_id}/fee-plan/classes/{class_id}",
    operation_id="setClassPlan",
    openapi_extra=allow("fee.settings"),
    response_model=s.FeePlanOut,
)
def set_class_plan(ctx: Ctx, year_id: UUID, class_id: UUID, body: s.ClassPlanUpdate) -> object:
    """Set the amounts of a class."""
    return setup.set_class(ctx, year_id, class_id, body)


@router.post(
    "/academic-years/{year_id}/fee-plan/copy",
    operation_id="copyFeePlan",
    openapi_extra=allow("fee.settings"),
    response_model=s.FeePlanOut,
)
def copy_fee_plan(ctx: Ctx, year_id: UUID, body: s.PlanCopy) -> object:
    """Copy to another year with changed amounts, or preview it."""
    return setup.copy(ctx, year_id, body)


@router.get(
    "/schools/{school_id}/concession-kinds",
    operation_id="listConcessionKinds",
    openapi_extra=allow("fee.view"),
    response_model=list[s.ConcessionKindOut],
)
def list_concession_kinds(ctx: Ctx, school_id: UUID) -> object:
    """Reasons for reductions."""
    return setup.kinds(ctx, school_id)


@router.post(
    "/schools/{school_id}/concession-kinds",
    operation_id="createConcessionKind",
    openapi_extra=allow("fee.settings"),
    status_code=201,
    response_model=s.ConcessionKindOut,
)
def create_concession_kind(ctx: Ctx, school_id: UUID, body: s.ConcessionKindCreate) -> object:
    """Add a reason."""
    return setup.add_kind(ctx, school_id, body)


@router.patch(
    "/concession-kinds/{concession_kind_id}",
    operation_id="updateConcessionKind",
    openapi_extra=allow("fee.settings"),
    response_model=s.ConcessionKindOut,
)
def update_concession_kind(
    ctx: Ctx, concession_kind_id: UUID, body: s.ConcessionKindUpdate
) -> object:
    """Rename, or stop using it."""
    return setup.update_kind(ctx, concession_kind_id, body)


@router.post(
    "/campuses/{campus_id}/fee-charges",
    operation_id="applyFeePlan",
    openapi_extra=allow("fee.charge"),
    tags=["Charges"],
    response_model=s.ApplyResult,
)
def apply_fee_plan(ctx: Ctx, campus_id: UUID, body: s.ApplyPlan) -> object:
    """Charge a class, or preview it. Nobody is charged twice."""
    return charging.apply(ctx, campus_id, body)


@router.get(
    "/campuses/{campus_id}/fee-mismatches",
    operation_id="listFeeMismatches",
    openapi_extra=allow("fee.view"),
    tags=["Charges"],
    response_model=list[s.Mismatch],
)
def list_fee_mismatches(ctx: Ctx, campus_id: UUID, year_id: UUID) -> object:
    """Students whose charges do not match the plan."""
    return charging.mismatches(ctx, campus_id, year_id)


@router.put(
    "/students/{student_id}/optional-fees",
    operation_id="setOptionalFees",
    openapi_extra=allow("fee.charge"),
    tags=["Charges"],
    response_model=s.Account,
)
def set_optional_fees(ctx: Ctx, student_id: UUID, body: s.OptionalFeesUpdate) -> object:
    """Choose optional fees of a student for a year."""
    return charging.set_optional(ctx, student_id, body)


@router.post(
    "/students/{student_id}/fee-charges",
    operation_id="addSingleCharge",
    openapi_extra=allow("fee.charge"),
    tags=["Charges"],
    status_code=201,
    response_model=s.Account,
)
def add_single_charge(ctx: Ctx, student_id: UUID, key: Key, body: s.SingleCharge) -> object:
    """Add one charge, such as for a lost book."""
    return charging.add_single(ctx, student_id, key, body)
