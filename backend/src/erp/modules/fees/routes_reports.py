"""Overdue dues, the day and reports. See contracts/openapi.yaml."""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Query, Response

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.fees import closing, following_up, reports
from erp.modules.fees import schemas as s
from erp.modules.students.public import SPREADSHEET, download

router = secure_router("Following up")
From = Annotated[date, Query(alias="from")]


@router.get(
    "/campuses/{campus_id}/overdue-fees",
    operation_id="listOverdueFees",
    openapi_extra=allow("fee.view"),
    response_model=s.Overdue,
)
def list_overdue_fees(ctx: Ctx, campus_id: UUID, class_id: UUID | None = None) -> object:
    """Students with overdue dues."""
    return following_up.overdue(ctx, campus_id, class_id)


@router.get(
    "/students/{student_id}/fee-follow-ups",
    operation_id="listFollowUps",
    openapi_extra=allow("fee.view"),
    response_model=list[s.FollowUp],
)
def list_follow_ups(ctx: Ctx, student_id: UUID) -> object:
    """Calls about dues."""
    return following_up.listing(ctx, student_id)


@router.post(
    "/students/{student_id}/fee-follow-ups",
    operation_id="addFollowUp",
    openapi_extra=allow("fee.collect"),
    status_code=201,
    response_model=s.FollowUp,
)
def add_follow_up(ctx: Ctx, student_id: UUID, body: s.FollowUpCreate) -> object:
    """Record a call and a promised date."""
    return following_up.add(ctx, student_id, body)


@router.get(
    "/schools/{school_id}/my-fee-day",
    operation_id="getOwnFeeDay",
    openapi_extra=allow("fee.collect"),
    tags=["Day and reports"],
    response_model=s.OwnDay,
)
def get_own_fee_day(ctx: Ctx, school_id: UUID, on: date | None = None) -> object:
    """What the signed-in person collected on a day."""
    return closing.view(ctx, school_id, on)


@router.post(
    "/schools/{school_id}/my-fee-day/close",
    operation_id="closeOwnFeeDay",
    openapi_extra=allow("fee.collect"),
    tags=["Day and reports"],
    response_model=s.OwnDay,
)
def close_own_fee_day(ctx: Ctx, school_id: UUID, body: s.CloseDay) -> object:
    """Close the day with the counted cash."""
    return closing.close(ctx, school_id, body)


@router.get(
    "/schools/{school_id}/fee-report",
    operation_id="getFeeReport",
    openapi_extra=allow("fee.view"),
    tags=["Day and reports"],
    response_model=s.Report,
)
def get_fee_report(
    ctx: Ctx,
    school_id: UUID,
    from_: From,
    to: date,
    group: Literal["day", "method", "fee_head", "class", "collector"],
    campus_id: UUID | None = None,
) -> object:
    """Collections of a period."""
    return reports.view(ctx, school_id, from_, to, group, campus_id)


@router.get(
    "/schools/{school_id}/fee-report/file",
    operation_id="downloadFeeReport",
    openapi_extra=allow("fee.export"),
    tags=["Day and reports"],
    response_class=Response,
    responses={
        200: {"content": {"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": {}}}
    },
)
def download_fee_report(
    ctx: Ctx, school_id: UUID, from_: From, to: date, campus_id: UUID | None = None
) -> Response:
    """The receipts and totals of a period as a spreadsheet."""
    return download(
        reports.download(ctx, school_id, from_, to, campus_id), SPREADSHEET, "fees.xlsx"
    )


@router.get(
    "/campuses/{campus_id}/overdue-fees/file",
    operation_id="downloadOverdueFees",
    openapi_extra=allow("fee.export"),
    tags=["Day and reports"],
    response_class=Response,
    responses={
        200: {"content": {"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": {}}}
    },
)
def download_overdue_fees(ctx: Ctx, campus_id: UUID, class_id: UUID | None = None) -> Response:
    """The overdue list as a spreadsheet."""
    return download(following_up.download(ctx, campus_id, class_id), SPREADSHEET, "fees.xlsx")
