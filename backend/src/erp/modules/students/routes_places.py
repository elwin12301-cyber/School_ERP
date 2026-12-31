"""Places, subject choices and promotion. See contracts/openapi.yaml."""

from datetime import date
from uuid import UUID

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.students import choices, places, promotion
from erp.modules.students import schemas as s

router = secure_router("Places in classes")


@router.get(
    "/sections/{section_id}/students",
    operation_id="listSectionStudents",
    openapi_extra=allow("student.view"),
    response_model=s.SectionList,
)
def list_section_students(ctx: Ctx, section_id: UUID, on: date | None = None) -> object:
    """The list of a section on a date."""
    return places.listing(ctx, section_id, on)


@router.post(
    "/sections/{section_id}/students",
    operation_id="enrolStudents",
    openapi_extra=allow("student.enrol"),
    status_code=201,
    response_model=s.SectionList,
)
def enrol_students(ctx: Ctx, section_id: UUID, body: s.Enrol) -> object:
    """Give several students a place, all or none."""
    return places.enrol(ctx, section_id, body)


@router.post(
    "/enrolments/{enrolment_id}/move",
    operation_id="moveStudent",
    openapi_extra=allow("student.enrol"),
    response_model=s.Place,
)
def move_student(ctx: Ctx, enrolment_id: UUID, body: s.Move) -> object:
    """Move to another section of the year from a date."""
    return places.move(ctx, enrolment_id, body)


@router.patch(
    "/enrolments/{enrolment_id}",
    operation_id="updatePlace",
    openapi_extra=allow("student.enrol"),
    response_model=s.Place,
)
def update_place(ctx: Ctx, enrolment_id: UUID, body: s.PlaceUpdate) -> object:
    """Change the roll number or first day."""
    return places.update(ctx, enrolment_id, body)


@router.delete(
    "/enrolments/{enrolment_id}",
    operation_id="removePlace",
    openapi_extra=allow("student.enrol"),
    status_code=204,
)
def remove_place(ctx: Ctx, enrolment_id: UUID) -> None:
    """Remove a place that starts today or later."""
    places.remove(ctx, enrolment_id)


@router.post(
    "/sections/{section_id}/roll-numbers",
    operation_id="giveRollNumbers",
    openapi_extra=allow("student.enrol"),
    response_model=list[s.RollNumber],
)
def give_roll_numbers(ctx: Ctx, section_id: UUID, body: s.RollNumbers) -> object:
    """Number the present students of a section, or preview it."""
    return places.give_roll_numbers(ctx, section_id, body)


@router.get(
    "/enrolments/{enrolment_id}/choices",
    operation_id="getChoices",
    openapi_extra=allow("student.view_personal"),
    response_model=s.Choices,
)
def get_choices(ctx: Ctx, enrolment_id: UUID) -> object:
    """Subjects chosen and offered."""
    return choices.view(ctx, enrolment_id)


@router.put(
    "/enrolments/{enrolment_id}/choices",
    operation_id="setChoices",
    openapi_extra=allow("student.enrol"),
    response_model=s.Choices,
)
def set_choices(ctx: Ctx, enrolment_id: UUID, body: s.ChoicesUpdate) -> object:
    """Record the combination and optional subjects."""
    return choices.save(ctx, enrolment_id, body)


@router.get(
    "/sections/{section_id}/promotion",
    operation_id="getPromotionPlan",
    openapi_extra=allow("student.enrol"),
    response_model=s.PromotionPlan,
)
def get_promotion_plan(ctx: Ctx, section_id: UUID, to_year_id: UUID) -> object:
    """Proposals for the next year."""
    return promotion.plan(ctx, section_id, to_year_id)


@router.post(
    "/sections/{section_id}/promotion",
    operation_id="promoteStudents",
    openapi_extra=allow("student.enrol"),
    response_model=s.PromotionResult,
)
def promote_students(ctx: Ctx, section_id: UUID, body: s.Promotion) -> object:
    """Save the decisions for a section, or preview them."""
    return promotion.save(ctx, section_id, body)
