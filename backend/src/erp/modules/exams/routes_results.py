"""Publishing, report cards and corrections. See contracts/openapi.yaml."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import Header, Response

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.exams import corrections, publishing, releases, results
from erp.modules.exams import schemas as s
from erp.modules.students.public import SPREADSHEET, download

router = secure_router("Results")
Key = Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=100)]


@router.get(
    "/campuses/{campus_id}/exam-progress",
    operation_id="getExamProgress",
    openapi_extra=allow("result.view_all"),
    response_model=s.Progress,
)
def get_exam_progress(ctx: Ctx, campus_id: UUID, exam_id: UUID) -> object:
    """Which sheets are missing."""
    return publishing.progress(ctx, campus_id, exam_id)


@router.get(
    "/sections/{section_id}/result-preview",
    operation_id="previewResults",
    openapi_extra=allow("result.publish"),
    response_model=s.Preview,
)
def preview_results(
    ctx: Ctx, section_id: UUID, kind: Literal["exam", "term", "year"], period_id: UUID
) -> object:
    """Calculated results before publishing, with notices."""
    return publishing.preview(ctx, section_id, kind, period_id)


@router.post(
    "/sections/{section_id}/publications",
    operation_id="publishResults",
    openapi_extra=allow("result.publish"),
    status_code=201,
    response_model=s.PublicationOut,
)
def publish_results(ctx: Ctx, section_id: UUID, key: Key, body: s.Publish) -> object:
    """Publish the results of a section exactly as previewed."""
    return publishing.publish(ctx, section_id, key, body)


@router.get(
    "/sections/{section_id}/publications",
    operation_id="listPublications",
    openapi_extra=allow("result.view"),
    response_model=list[s.PublicationOut],
)
def list_publications(ctx: Ctx, section_id: UUID) -> object:
    """What was published."""
    return publishing.listing_of(ctx, section_id)


@router.get(
    "/sections/{section_id}/results",
    operation_id="getResultSheet",
    openapi_extra=allow("result.view"),
    response_model=s.ResultSheet,
)
def get_result_sheet(
    ctx: Ctx, section_id: UUID, kind: Literal["exam", "term", "year"], period_id: UUID
) -> object:
    """Published results with averages."""
    return results.sheet(ctx, section_id, kind, period_id)


@router.get(
    "/sections/{section_id}/results/file",
    operation_id="downloadResultSheet",
    openapi_extra=allow("result.export"),
    response_class=Response,
    responses={
        200: {"content": {"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": {}}}
    },
)
def download_result_sheet(
    ctx: Ctx, section_id: UUID, kind: Literal["exam", "term", "year"], period_id: UUID
) -> Response:
    """The result sheet as a spreadsheet."""
    return download(
        results.download_sheet(ctx, section_id, kind, period_id), SPREADSHEET, "results.xlsx"
    )


@router.get(
    "/sections/{section_id}/report-cards",
    operation_id="listReportCards",
    openapi_extra=allow("result.view"),
    response_model=list[s.ReportCardOut],
)
def list_report_cards(
    ctx: Ctx, section_id: UUID, kind: Literal["exam", "term", "year"], period_id: UUID
) -> object:
    """Latest report cards of a section, for printing."""
    return results.section_cards(ctx, section_id, kind, period_id)


@router.get(
    "/students/{student_id}/report-cards",
    operation_id="listStudentReportCards",
    openapi_extra=allow("result.view"),
    response_model=list[s.ReportCardOut],
)
def list_student_report_cards(ctx: Ctx, student_id: UUID) -> object:
    """All report cards of a student."""
    return results.student_cards(ctx, student_id)


@router.get(
    "/report-cards/{report_card_id}",
    operation_id="getReportCard",
    openapi_extra=allow("result.view"),
    response_model=s.ReportCardOut,
)
def get_report_card(ctx: Ctx, report_card_id: UUID) -> object:
    """One issue of a report card, with its calculation."""
    return results.card(ctx, report_card_id)


@router.post(
    "/report-cards/{report_card_id}/corrections",
    operation_id="askCorrection",
    openapi_extra=allow("result.correct"),
    tags=["Corrections"],
    status_code=201,
    response_model=s.Correction,
)
def ask_correction(ctx: Ctx, report_card_id: UUID, key: Key, body: s.CorrectionCreate) -> object:
    """Ask to correct something published."""
    return corrections.ask(ctx, report_card_id, key, body)


@router.get(
    "/schools/{school_id}/result-corrections",
    operation_id="listCorrections",
    openapi_extra=allow("result.view"),
    tags=["Corrections"],
    response_model=s.CorrectionPage,
)
def list_corrections(
    ctx: Ctx,
    school_id: UUID,
    status: Literal["waiting", "approved", "refused", "withdrawn"] | None = None,
    student_id: UUID | None = None,
    cursor: str | None = None,
) -> object:
    """Requests, newest first."""
    return corrections.listing(ctx, school_id, status, student_id, cursor)


@router.post(
    "/result-corrections/{correction_id}/decision",
    operation_id="decideCorrection",
    openapi_extra=allow("result.approve"),
    tags=["Corrections"],
    response_model=s.Correction,
)
def decide_correction(ctx: Ctx, correction_id: UUID, body: s.Decision) -> object:
    """Approve or refuse. Never by the person who asked."""
    return corrections.decide(ctx, correction_id, body)


@router.post(
    "/result-corrections/{correction_id}/withdraw",
    operation_id="withdrawCorrection",
    openapi_extra=allow("result.correct"),
    tags=["Corrections"],
    response_model=s.Correction,
)
def withdraw_correction(ctx: Ctx, correction_id: UUID) -> object:
    """Take back your own waiting request."""
    return corrections.withdraw(ctx, correction_id)


@router.get(
    "/publications/{publication_id}/release",
    operation_id="getResultRelease",
    openapi_extra=allow("result.view"),
    response_model=s.Release,
)
def get_result_release(ctx: Ctx, publication_id: UUID) -> object:
    """When families see the results."""
    return releases.view(ctx, publication_id)


@router.put(
    "/publications/{publication_id}/release",
    operation_id="saveResultRelease",
    openapi_extra=allow("result.publish"),
    response_model=s.Release,
)
def save_result_release(ctx: Ctx, publication_id: UUID, body: s.ReleaseSave) -> object:
    """Choose it, until the time has passed."""
    return releases.save(ctx, publication_id, body)
