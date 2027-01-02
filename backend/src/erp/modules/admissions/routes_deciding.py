"""Decisions, the waiting list, draws and admitting. See contracts/openapi.yaml."""

from uuid import UUID

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.admissions import admitting, deciding
from erp.modules.admissions import schemas as s

router = secure_router("Decisions")
WAITING = "/admission-classes/{round_class_id}/waiting-list"
DRAWS = "/admission-classes/{round_class_id}/draws"


@router.get(
    "/admission-rounds/{round_id}/seats",
    operation_id="getRoundSeats",
    openapi_extra=allow("admission.view"),
    response_model=list[s.Seats],
)
def get_round_seats(ctx: Ctx, round_id: UUID) -> object:
    """Seats, offers and places for each class of a round."""
    return deciding.seats(ctx, round_id)


@router.post(
    "/admissions/schools/{school_id}/decisions",
    operation_id="decideApplications",
    openapi_extra=allow("admission.decide"),
    response_model=list[s.Application],
)
def decide_applications(ctx: Ctx, school_id: UUID, body: s.Decide) -> object:
    """Offer a place, put on the waiting list, or do not select."""
    return deciding.decide(ctx, school_id, body)


@router.post(
    "/admission-applications/{application_id}/offer-answer",
    operation_id="recordOfferAnswer",
    openapi_extra=allow("admission.handle"),
    response_model=s.Application,
)
def record_offer_answer(ctx: Ctx, application_id: UUID, body: s.OfferAnswer) -> object:
    """Record what the family answered."""
    return deciding.record_answer(ctx, application_id, body)


@router.get(
    WAITING,
    operation_id="getWaitingList",
    openapi_extra=allow("admission.view"),
    response_model=list[s.ApplicationLine],
)
def get_waiting_list(ctx: Ctx, round_class_id: UUID) -> object:
    """The waiting list of a class, in order."""
    return deciding.waiting_list(ctx, round_class_id)


@router.put(
    WAITING,
    operation_id="orderWaitingList",
    openapi_extra=allow("admission.decide"),
    response_model=list[s.ApplicationLine],
)
def order_waiting_list(ctx: Ctx, round_class_id: UUID, body: s.WaitingOrder) -> object:
    """Change the order, with a reason."""
    return deciding.order_waiting_list(ctx, round_class_id, body)


@router.get(
    DRAWS,
    operation_id="listDraws",
    openapi_extra=allow("admission.view"),
    response_model=list[s.Draw],
)
def list_draws(ctx: Ctx, round_class_id: UUID) -> object:
    """Every draw that was held for a class."""
    return deciding.draws(ctx, round_class_id)


@router.post(
    DRAWS,
    operation_id="holdDraw",
    openapi_extra=allow("admission.decide"),
    status_code=201,
    response_model=s.Draw,
)
def hold_draw(ctx: Ctx, round_class_id: UUID, body: s.DrawRun) -> object:
    """Hold a draw."""
    return deciding.hold_draw(ctx, round_class_id, body)


@router.get(
    "/admission-applications/{application_id}/admission-proposal",
    operation_id="proposeAdmission",
    openapi_extra=allow("admission.admit"),
    response_model=s.AdmitProposal,
)
def propose_admission(ctx: Ctx, application_id: UUID) -> object:
    """Who may already be known, before admitting."""
    return admitting.proposal(ctx, application_id)


@router.post(
    "/admission-applications/{application_id}/admit",
    operation_id="admitApplicant",
    openapi_extra=allow("admission.admit"),
    status_code=201,
    response_model=s.Admitted,
)
def admit_applicant(ctx: Ctx, application_id: UUID, body: s.Admit) -> object:
    """Make the student."""
    return admitting.admit(ctx, application_id, body)
