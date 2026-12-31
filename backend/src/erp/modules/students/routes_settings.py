"""Student settings and houses. See contracts/openapi.yaml."""

from uuid import UUID

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.students import houses, settings
from erp.modules.students import schemas as s

router = secure_router("Student settings and houses")


@router.get(
    "/schools/{school_id}/student-settings",
    operation_id="getStudentSettings",
    openapi_extra=allow("student.manage"),
    response_model=s.StudentSettings,
)
def get_student_settings(ctx: Ctx, school_id: UUID) -> object:
    """Number pattern and details for government reporting."""
    return settings.view(ctx, school_id)


@router.patch(
    "/schools/{school_id}/student-settings",
    operation_id="updateStudentSettings",
    openapi_extra=allow("student.settings"),
    response_model=s.StudentSettings,
)
def update_student_settings(ctx: Ctx, school_id: UUID, body: s.StudentSettingsUpdate) -> object:
    """Change them."""
    return settings.update(ctx, school_id, body)


@router.get(
    "/schools/{school_id}/houses",
    operation_id="listHouses",
    openapi_extra=allow("student.view"),
    response_model=list[s.House],
)
def list_houses(ctx: Ctx, school_id: UUID) -> object:
    """Houses by name."""
    return houses.listing(ctx, school_id)


@router.post(
    "/schools/{school_id}/houses",
    operation_id="createHouse",
    openapi_extra=allow("student.settings"),
    status_code=201,
    response_model=s.House,
)
def create_house(ctx: Ctx, school_id: UUID, body: s.HouseCreate) -> object:
    """Add a house."""
    return houses.add(ctx, school_id, body)


@router.patch(
    "/houses/{house_id}",
    operation_id="updateHouse",
    openapi_extra=allow("student.settings"),
    response_model=s.House,
)
def update_house(ctx: Ctx, house_id: UUID, body: s.HouseUpdate) -> object:
    """Rename, deactivate or reactivate."""
    return houses.update(ctx, house_id, body)


@router.delete(
    "/houses/{house_id}",
    operation_id="deleteHouse",
    openapi_extra=allow("student.settings"),
    status_code=204,
)
def delete_house(ctx: Ctx, house_id: UUID) -> None:
    """Delete a house nobody was in."""
    houses.remove(ctx, house_id)


@router.post(
    "/sections/{section_id}/houses",
    operation_id="shareOutHouses",
    openapi_extra=allow("student.manage"),
    response_model=s.HouseShareResult,
)
def share_out_houses(ctx: Ctx, section_id: UUID, body: s.HouseShare) -> object:
    """Share the students of a section between the houses, or preview it."""
    return houses.share_out(ctx, section_id, body)
