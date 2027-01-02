"""Figures and downloads of admissions. See contracts/openapi.yaml."""

from uuid import UUID

from fastapi import Response

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.admissions import reports
from erp.modules.admissions import schemas as s

router = secure_router("Enquiries and reports")
SPREADSHEET = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.get(
    "/admission-rounds/{round_id}/report",
    operation_id="getAdmissionReport",
    openapi_extra=allow("admission.view"),
    response_model=s.Report,
)
def get_admission_report(ctx: Ctx, round_id: UUID) -> object:
    """Figures by class and source."""
    return reports.report(ctx, round_id)


@router.get(
    "/admission-rounds/{round_id}/export",
    operation_id="downloadApplications",
    openapi_extra=allow("admission.export"),
    response_class=Response,
    responses={200: {"content": {SPREADSHEET: {}}}},
)
def download_applications(ctx: Ctx, round_id: UUID) -> Response:
    """The list as a spreadsheet. Needs a recent confirmation of identity."""
    return Response(
        reports.export(ctx, round_id),
        media_type=SPREADSHEET,
        headers={"Content-Disposition": 'attachment; filename="applications.xlsx"'},
    )
