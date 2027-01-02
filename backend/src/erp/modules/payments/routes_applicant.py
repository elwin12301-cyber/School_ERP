"""The family of an applicant pays online. See the contract of feature 008."""

from uuid import UUID

from erp.core.idempotency import IdempotencyKey
from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.payments import applicant
from erp.modules.payments import schemas as s

router = secure_router("Public")


@router.post(
    "/apply/application/payments",
    operation_id="startApplicantPayment",
    openapi_extra=allow("applicant"),
    status_code=201,
    response_model=s.Attempt,
)
def start_applicant_payment(ctx: Ctx, body: s.PayStart, key: IdempotencyKey = None) -> object:
    """Start to pay online."""
    return applicant.start(ctx, key, body.kind, body.expected)


@router.get(
    "/apply/application/payments/{attempt_id}",
    operation_id="getApplicantPayment",
    openapi_extra=allow("applicant"),
    response_model=s.Attempt,
)
def get_applicant_payment(ctx: Ctx, attempt_id: UUID) -> object:
    """State of a payment."""
    return applicant.view(ctx, attempt_id)
