from uuid import UUID

from fastapi import status

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.academics import sections
from erp.modules.academics.schemas import SectionOut, SectionsCreate, SectionUpdate, given

router = secure_router("Sections")
VIEW, MANAGE = allow("academic.view"), allow("section.manage")


@router.get(
    "/academic-years/{year_id}/sections",
    operation_id="listSections",
    openapi_extra=VIEW,
    response_model=list[SectionOut],
)
def list_sections(
    ctx: Ctx, year_id: UUID, campus_id: UUID | None = None, class_id: UUID | None = None
) -> object:
    return sections.listing(ctx, year_id, campus_id, class_id)


@router.post(
    "/academic-years/{year_id}/sections",
    operation_id="createSections",
    openapi_extra=MANAGE,
    status_code=status.HTTP_201_CREATED,
    response_model=list[SectionOut],
)
def create_sections(ctx: Ctx, year_id: UUID, body: SectionsCreate) -> object:
    wanted = [s.model_dump() for s in body.sections]
    return sections.add(ctx, year_id, body.class_id, body.campus_id, wanted)


@router.get(
    "/sections/{section_id}",
    operation_id="getSection",
    openapi_extra=VIEW,
    response_model=SectionOut,
)
def get_section(ctx: Ctx, section_id: UUID) -> object:
    return sections.get(ctx, section_id)


@router.patch(
    "/sections/{section_id}",
    operation_id="updateSection",
    openapi_extra=MANAGE,
    response_model=SectionOut,
)
def update_section(ctx: Ctx, section_id: UUID, body: SectionUpdate) -> object:
    values = given(body, "name", "capacity", "medium", "room")
    return sections.update(ctx, section_id, body.version, values)


@router.delete(
    "/sections/{section_id}",
    operation_id="deleteSection",
    openapi_extra=MANAGE,
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_section(ctx: Ctx, section_id: UUID) -> None:
    sections.remove(ctx, section_id)
