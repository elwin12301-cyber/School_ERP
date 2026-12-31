"""Registers and reports. See contracts/openapi.yaml."""

from datetime import date
from uuid import UUID

from fastapi import Response

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.attendance import registers, reports
from erp.modules.attendance import schemas as s
from erp.modules.students.public import SPREADSHEET, download

router = secure_router("Registers")


@router.get(
    "/me/attendance",
    operation_id="listOwnRegisters",
    openapi_extra=allow("attendance.view"),
    response_model=list[s.OwnSection],
)
def list_own_registers(ctx: Ctx) -> object:
    """Sections of the class teacher, and whether today is marked."""
    return registers.own(ctx)


@router.get(
    "/sections/{section_id}/attendance/{on}",
    operation_id="getRegister",
    openapi_extra=allow("attendance.view"),
    response_model=s.Register,
)
def get_register(ctx: Ctx, section_id: UUID, on: date) -> object:
    """The register of a section on a date."""
    return registers.view(ctx, section_id, on)


@router.put(
    "/sections/{section_id}/attendance/{on}",
    operation_id="saveRegister",
    openapi_extra=allow("attendance.mark"),
    response_model=s.Register,
)
def save_register(ctx: Ctx, section_id: UUID, on: date, body: s.RegisterSave) -> object:
    """Mark the section, or change its marks. Late changes also need attendance.correct."""
    return registers.save(ctx, section_id, on, body)


@router.get(
    "/sections/{section_id}/attendance/{on}/changes",
    operation_id="listRegisterChanges",
    openapi_extra=allow("attendance.view"),
    response_model=list[s.MarkChange],
)
def list_register_changes(ctx: Ctx, section_id: UUID, on: date) -> object:
    """Earlier values, newest first."""
    return registers.history(ctx, section_id, on)


@router.get(
    "/sections/{section_id}/attendance-month",
    operation_id="getMonthRegister",
    openapi_extra=allow("attendance.view"),
    response_model=s.MonthRegister,
)
def get_month_register(ctx: Ctx, section_id: UUID, month: s.Month) -> object:
    """The register of a month."""
    return reports.month(ctx, section_id, month)


@router.get(
    "/sections/{section_id}/attendance-month/file",
    operation_id="downloadMonthRegister",
    openapi_extra=allow("attendance.export"),
    response_class=Response,
    responses={
        200: {"content": {"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": {}}}
    },
)
def download_month_register(ctx: Ctx, section_id: UUID, month: s.Month) -> Response:
    """The same as a spreadsheet."""
    return download(reports.download(ctx, section_id, month), SPREADSHEET, "attendance.xlsx")


@router.get(
    "/students/{student_id}/attendance",
    operation_id="getStudentAttendance",
    openapi_extra=allow("attendance.view"),
    response_model=s.StudentAttendance,
)
def get_student_attendance(ctx: Ctx, student_id: UUID, year_id: UUID) -> object:
    """One student in a year."""
    return reports.student(ctx, student_id, year_id)
