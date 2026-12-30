from uuid import UUID

from fastapi import status

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.academics import catalogue
from erp.modules.academics.schemas import (
    BoardCreate,
    BoardOut,
    BoardUpdate,
    ClassesCreate,
    ClassOrder,
    ClassOut,
    ClassUpdate,
    SuggestionsOut,
    given,
)

router = secure_router("Boards, classes and subjects")
VIEW, MANAGE = allow("academic.view"), allow("academic.manage")
CREATED, NOTHING = status.HTTP_201_CREATED, status.HTTP_204_NO_CONTENT


@router.get(
    "/academic-suggestions",
    operation_id="getAcademicSuggestions",
    openapi_extra=VIEW,
    response_model=SuggestionsOut,
)
def get_suggestions(ctx: Ctx) -> object:
    return catalogue.suggestions()


@router.get(
    "/schools/{school_id}/boards",
    operation_id="listBoards",
    openapi_extra=VIEW,
    response_model=list[BoardOut],
)
def list_boards(ctx: Ctx, school_id: UUID) -> object:
    return catalogue.boards(ctx, school_id)


@router.post(
    "/schools/{school_id}/boards",
    operation_id="createBoard",
    openapi_extra=MANAGE,
    status_code=CREATED,
    response_model=BoardOut,
)
def create_board(ctx: Ctx, school_id: UUID, body: BoardCreate) -> object:
    return catalogue.add_board(ctx, school_id, body.name, body.board_key)


@router.patch(
    "/boards/{board_id}",
    operation_id="updateBoard",
    openapi_extra=MANAGE,
    response_model=BoardOut,
)
def update_board(ctx: Ctx, board_id: UUID, body: BoardUpdate) -> object:
    return catalogue.rename_board(ctx, board_id, body.version, body.name)


@router.delete(
    "/boards/{board_id}",
    operation_id="deleteBoard",
    openapi_extra=MANAGE,
    status_code=NOTHING,
)
def delete_board(ctx: Ctx, board_id: UUID) -> None:
    catalogue.remove_board(ctx, board_id)


@router.get(
    "/schools/{school_id}/classes",
    operation_id="listClasses",
    openapi_extra=VIEW,
    response_model=list[ClassOut],
)
def list_classes(ctx: Ctx, school_id: UUID) -> object:
    return catalogue.classes(ctx, school_id)


@router.post(
    "/schools/{school_id}/classes",
    operation_id="createClasses",
    openapi_extra=MANAGE,
    status_code=CREATED,
    response_model=list[ClassOut],
)
def create_classes(ctx: Ctx, school_id: UUID, body: ClassesCreate) -> object:
    return catalogue.add_classes(ctx, school_id, body.names, body.board_id)


@router.put(
    "/schools/{school_id}/classes/order",
    operation_id="orderClasses",
    openapi_extra=MANAGE,
    response_model=list[ClassOut],
)
def order_classes(ctx: Ctx, school_id: UUID, body: ClassOrder) -> object:
    return catalogue.order_classes(ctx, school_id, body.class_ids)


@router.patch(
    "/classes/{class_id}",
    operation_id="updateClass",
    openapi_extra=MANAGE,
    response_model=ClassOut,
)
def update_class(ctx: Ctx, class_id: UUID, body: ClassUpdate) -> object:
    return catalogue.update_class(ctx, class_id, body.version, given(body))


@router.delete(
    "/classes/{class_id}",
    operation_id="deleteClass",
    openapi_extra=MANAGE,
    status_code=NOTHING,
)
def delete_class(ctx: Ctx, class_id: UUID) -> None:
    catalogue.remove_class(ctx, class_id)
