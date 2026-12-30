from uuid import UUID

from fastapi import status

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.academics import catalogue, class_setup
from erp.modules.academics.schemas import (
    BoardCreate,
    BoardOut,
    BoardUpdate,
    ClassesCreate,
    ClassOrder,
    ClassOut,
    ClassSubjectsCopy,
    ClassSubjectsResult,
    ClassSubjectsUpdate,
    ClassUpdate,
    CombinationCreate,
    CombinationOut,
    CombinationUpdate,
    SubjectOut,
    SubjectsCreate,
    SubjectUpdate,
    SuggestionsOut,
    YearClassOut,
    given,
)

router = secure_router("Boards, classes and subjects")
in_year = secure_router("Classes in a year")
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


@router.get(
    "/schools/{school_id}/subjects",
    operation_id="listSubjects",
    openapi_extra=VIEW,
    response_model=list[SubjectOut],
)
def list_subjects(ctx: Ctx, school_id: UUID) -> object:
    return catalogue.subjects(ctx, school_id)


@router.post(
    "/schools/{school_id}/subjects",
    operation_id="createSubjects",
    openapi_extra=MANAGE,
    status_code=CREATED,
    response_model=list[SubjectOut],
)
def create_subjects(ctx: Ctx, school_id: UUID, body: SubjectsCreate) -> object:
    return catalogue.add_subjects(ctx, school_id, [s.model_dump() for s in body.subjects])


@router.patch(
    "/subjects/{subject_id}",
    operation_id="updateSubject",
    openapi_extra=MANAGE,
    response_model=SubjectOut,
)
def update_subject(ctx: Ctx, subject_id: UUID, body: SubjectUpdate) -> object:
    return catalogue.update_subject(ctx, subject_id, body.version, given(body, "code"))


@router.delete(
    "/subjects/{subject_id}",
    operation_id="deleteSubject",
    openapi_extra=MANAGE,
    status_code=NOTHING,
)
def delete_subject(ctx: Ctx, subject_id: UUID) -> None:
    catalogue.remove_subject(ctx, subject_id)


@in_year.get(
    "/academic-years/{year_id}/classes",
    operation_id="listYearClasses",
    openapi_extra=VIEW,
    response_model=list[YearClassOut],
)
def list_year_classes(ctx: Ctx, year_id: UUID) -> object:
    return class_setup.listing(ctx, year_id)


@in_year.get(
    "/academic-years/{year_id}/classes/{class_id}",
    operation_id="getYearClass",
    openapi_extra=VIEW,
    response_model=YearClassOut,
)
def get_year_class(ctx: Ctx, year_id: UUID, class_id: UUID) -> object:
    return class_setup.get(ctx, year_id, class_id)


@in_year.put(
    "/academic-years/{year_id}/classes/{class_id}/subjects",
    operation_id="setClassSubjects",
    openapi_extra=MANAGE,
    response_model=ClassSubjectsResult,
)
def set_class_subjects(
    ctx: Ctx, year_id: UUID, class_id: UUID, body: ClassSubjectsUpdate
) -> object:
    return class_setup.set_subjects(
        ctx,
        year_id,
        class_id,
        body.version,
        [(s.subject_id, s.requirement) for s in body.subjects],
        body.preview,
    )


@in_year.post(
    "/academic-years/{year_id}/classes/{class_id}/subjects/copy",
    operation_id="copyClassSubjects",
    openapi_extra=MANAGE,
    response_model=ClassSubjectsResult,
)
def copy_class_subjects(ctx: Ctx, year_id: UUID, class_id: UUID, body: ClassSubjectsCopy) -> object:
    return class_setup.copy_subjects(ctx, year_id, class_id, body.class_ids, body.preview)


@in_year.post(
    "/academic-years/{year_id}/classes/{class_id}/combinations",
    operation_id="createCombination",
    openapi_extra=MANAGE,
    status_code=CREATED,
    response_model=CombinationOut,
)
def create_combination(ctx: Ctx, year_id: UUID, class_id: UUID, body: CombinationCreate) -> object:
    return class_setup.add_combination(ctx, year_id, class_id, body.name, body.class_subject_ids)


@in_year.patch(
    "/combinations/{combination_id}",
    operation_id="updateCombination",
    openapi_extra=MANAGE,
    response_model=CombinationOut,
)
def update_combination(ctx: Ctx, combination_id: UUID, body: CombinationUpdate) -> object:
    return class_setup.update_combination(ctx, combination_id, body.version, given(body))


@in_year.delete(
    "/combinations/{combination_id}",
    operation_id="deleteCombination",
    openapi_extra=MANAGE,
    status_code=NOTHING,
)
def delete_combination(ctx: Ctx, combination_id: UUID) -> None:
    class_setup.remove_combination(ctx, combination_id)
