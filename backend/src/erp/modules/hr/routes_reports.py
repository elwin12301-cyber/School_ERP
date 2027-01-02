"""The staff report and list. See contracts/openapi.yaml."""

from uuid import UUID

from fastapi import Response

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.hr import reports
from erp.modules.hr import schemas as s

router = secure_router("Staff")
SPREADSHEET = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.get(
    "/hr/schools/{school_id}/report",
    operation_id="getStaffReport",
    openapi_extra=allow("hr.view"),
    response_model=s.Report,
)
def staff_report(ctx: Ctx, school_id: UUID) -> object:
    """Staff by type and campus, and documents that run out."""
    return reports.view(ctx, school_id)


@router.get(
    "/hr/schools/{school_id}/export",
    operation_id="downloadStaffList",
    openapi_extra=allow("hr.export"),
    response_class=Response,
    responses={200: {"content": {SPREADSHEET: {}}}},
)
def download_staff_list(ctx: Ctx, school_id: UUID) -> Response:
    """The staff list as a spreadsheet. The download is recorded."""
    return Response(
        reports.download(ctx, school_id),
        media_type=SPREADSHEET,
        headers={
            "Content-Disposition": 'attachment; filename="staff.xlsx"',
            "Cache-Control": "no-store",
        },
    )
