from uuid import UUID

from fastapi import status

from erp.core.request_context import Ctx, allow, secure_router
from erp.core.schemas import ReasonInput
from erp.modules.academics import year_copy, years
from erp.modules.academics.schemas import (
    MakeCurrent,
    ProgressOut,
    YearCopy,
    YearCopyResult,
    YearCreate,
    YearOut,
    YearUpdate,
    given,
)

router = secure_router("Years")
VIEW, MANAGE, REOPEN = allow("academic.view"), allow("academic.manage"), allow("academic.reopen")


@router.get(
    "/schools/{school_id}/academic-years",
    operation_id="listAcademicYears",
    openapi_extra=VIEW,
    response_model=list[YearOut],
)
def list_years(ctx: Ctx, school_id: UUID) -> object:
    return years.listing(ctx, school_id)


@router.post(
    "/schools/{school_id}/academic-years",
    operation_id="createAcademicYear",
    openapi_extra=MANAGE,
    status_code=status.HTTP_201_CREATED,
    response_model=YearOut,
)
def create_year(ctx: Ctx, school_id: UUID, body: YearCreate) -> object:
    return years.create(ctx, school_id, given(body), [t.model_dump() for t in body.terms])


@router.get(
    "/academic-years/{year_id}",
    operation_id="getAcademicYear",
    openapi_extra=VIEW,
    response_model=YearOut,
)
def get_year(ctx: Ctx, year_id: UUID) -> object:
    return years.get(ctx, year_id)


@router.patch(
    "/academic-years/{year_id}",
    operation_id="updateAcademicYear",
    openapi_extra=MANAGE,
    response_model=YearOut,
)
def update_year(ctx: Ctx, year_id: UUID, body: YearUpdate) -> object:
    terms = None if body.terms is None else [t.model_dump() for t in body.terms]
    return years.update(ctx, year_id, body.version, given(body), terms)


@router.delete(
    "/academic-years/{year_id}",
    operation_id="deleteAcademicYear",
    openapi_extra=MANAGE,
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_year(ctx: Ctx, year_id: UUID) -> None:
    years.remove(ctx, year_id)


@router.get(
    "/academic-years/{year_id}/progress",
    operation_id="getYearProgress",
    openapi_extra=VIEW,
    response_model=ProgressOut,
)
def get_progress(ctx: Ctx, year_id: UUID) -> object:
    return years.progress(ctx, year_id)


@router.post(
    "/academic-years/{year_id}/make-current",
    operation_id="makeYearCurrent",
    openapi_extra=MANAGE,
    response_model=YearOut,
)
def make_current(ctx: Ctx, year_id: UUID, body: MakeCurrent) -> object:
    return years.make_current(
        ctx, year_id, body.version, body.closes_year_id, body.undecided_students
    )


@router.post(
    "/academic-years/{year_id}/reopen",
    operation_id="reopenAcademicYear",
    openapi_extra=REOPEN,
    response_model=YearOut,
)
def reopen_year(ctx: Ctx, year_id: UUID, body: ReasonInput) -> object:
    return years.reopen(ctx, year_id, body.reason)


@router.post(
    "/academic-years/{year_id}/close",
    operation_id="closeAcademicYear",
    openapi_extra=REOPEN,
    response_model=YearOut,
)
def close_year(ctx: Ctx, year_id: UUID) -> object:
    return years.close(ctx, year_id)


@router.post(
    "/academic-years/{year_id}/copy",
    operation_id="copyAcademicYear",
    openapi_extra=MANAGE,
    response_model=YearCopyResult,
)
def copy_year(ctx: Ctx, year_id: UUID, body: YearCopy) -> object:
    values = body.model_dump(include={"name", "starts_on", "ends_on"})
    terms = [t.model_dump() for t in body.terms]
    return year_copy.copy_year(ctx, year_id, values, terms, body.include, body.preview)
