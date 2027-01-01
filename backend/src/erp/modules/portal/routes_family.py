"""What guardians use. See contracts/openapi.yaml."""

from typing import Annotated
from uuid import UUID

from fastapi import Header, Query, Response

from erp.adapters import pdf
from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.portal import family, money
from erp.modules.portal import schemas as s
from erp.modules.students.public import download

router = secure_router("Family")
CHILD = "/family/children/{student_id}"
Key = Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=100)]
Month = Annotated[str | None, Query(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")]


@router.get(
    "/family",
    operation_id="getFamily",
    openapi_extra=allow("guardian"),
    response_model=s.Family,
)
def get_family(ctx: Ctx) -> object:
    """Own children, and notices to read."""
    return family.home(ctx)


@router.post(
    "/family/notice-readings",
    operation_id="readPortalNotice",
    openapi_extra=allow("guardian"),
    status_code=204,
)
def read_portal_notice(ctx: Ctx, body: s.NoticeReading) -> None:
    """Record that a notice was shown."""
    family.read_notice(ctx, body)


@router.get(
    CHILD,
    operation_id="getChild",
    openapi_extra=allow("guardian"),
    response_model=s.ChildOverview,
)
def get_child(ctx: Ctx, student_id: UUID) -> object:
    """What matters now."""
    return family.overview(ctx, student_id)


@router.get(
    CHILD + "/photo",
    operation_id="getChildPhoto",
    openapi_extra=allow("guardian"),
    response_class=Response,
    responses={200: {"content": {"image/webp": {}}}},
)
def get_child_photo(ctx: Ctx, student_id: UUID) -> Response:
    """Photograph."""
    # Not kept by the browser, which a family may share.
    return Response(
        family.photo(ctx, student_id),
        media_type="image/webp",
        headers={"Cache-Control": "no-store"},
    )


@router.get(
    CHILD + "/attendance",
    operation_id="getChildAttendance",
    openapi_extra=allow("guardian"),
    response_model=s.FamilyAttendance,
)
def get_child_attendance(ctx: Ctx, student_id: UUID, month: Month = None) -> object:
    """One month, and the percentage of the year."""
    return family.month(ctx, student_id, month)


@router.get(
    CHILD + "/results",
    operation_id="listChildResults",
    openapi_extra=allow("guardian"),
    response_model=list[s.FamilyResult],
)
def list_child_results(ctx: Ctx, student_id: UUID) -> object:
    """Released report cards, newest first."""
    return family.results(ctx, student_id)


@router.get(
    CHILD + "/results/{report_card_id}",
    operation_id="getChildReportCard",
    openapi_extra=allow("guardian"),
    response_model=s.FamilyCard,
)
def get_child_report_card(ctx: Ctx, student_id: UUID, report_card_id: UUID) -> object:
    """One report card."""
    return family.card(ctx, student_id, report_card_id)


@router.get(
    CHILD + "/results/{report_card_id}/file",
    operation_id="downloadChildReportCard",
    openapi_extra=allow("guardian"),
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
def download_child_report_card(ctx: Ctx, student_id: UUID, report_card_id: UUID) -> Response:
    """The report card as a PDF file."""
    return download(family.card_file(ctx, student_id, report_card_id), pdf.TYPE, "report-card.pdf")


@router.get(
    CHILD + "/exam-papers",
    operation_id="listChildExamPapers",
    openapi_extra=allow("guardian"),
    response_model=list[s.FamilyPaper],
)
def list_child_exam_papers(ctx: Ctx, student_id: UUID) -> object:
    """Coming papers that the child takes."""
    return family.papers(ctx, student_id)


@router.get(
    CHILD + "/leave-requests",
    operation_id="listChildLeaveRequests",
    openapi_extra=allow("guardian"),
    response_model=list[s.FamilyLeave],
)
def list_child_leave_requests(ctx: Ctx, student_id: UUID) -> object:
    """Requests of this child."""
    return family.leave(ctx, student_id)


@router.post(
    CHILD + "/leave-requests",
    operation_id="askChildLeave",
    openapi_extra=allow("guardian"),
    status_code=201,
    response_model=s.FamilyLeave,
)
def ask_child_leave(ctx: Ctx, student_id: UUID, key: Key, body: s.FamilyLeaveCreate) -> object:
    """Ask for leave."""
    return family.ask_leave(ctx, student_id, key, body)


@router.post(
    CHILD + "/leave-requests/{leave_request_id}/withdraw",
    operation_id="withdrawChildLeave",
    openapi_extra=allow("guardian"),
    response_model=s.FamilyLeave,
)
def withdraw_child_leave(ctx: Ctx, student_id: UUID, leave_request_id: UUID) -> object:
    """Take back an unanswered request."""
    return family.withdraw_leave(ctx, student_id, leave_request_id)


@router.get(
    CHILD + "/fees",
    operation_id="getChildFees",
    openapi_extra=allow("guardian"),
    response_model=s.FamilyFees,
)
def get_child_fees(ctx: Ctx, student_id: UUID) -> object:
    """Dues, advance and receipts."""
    return money.view(ctx, student_id)


@router.post(
    CHILD + "/payments",
    operation_id="startPayment",
    openapi_extra=allow("guardian"),
    status_code=201,
    response_model=s.Payment,
)
def start_payment(ctx: Ctx, student_id: UUID, body: s.PaymentStart, idempotency_key: Key) -> object:
    """Start to pay. The server decides the amount."""
    return money.pay(ctx, student_id, idempotency_key, body)


@router.get(
    CHILD + "/payments/{attempt_id}",
    operation_id="getPayment",
    openapi_extra=allow("guardian"),
    response_model=s.Payment,
)
def get_payment(ctx: Ctx, student_id: UUID, attempt_id: UUID) -> object:
    """State of a payment. Asks the provider if there is no answer yet."""
    return money.payment(ctx, student_id, attempt_id)


@router.get(
    CHILD + "/receipts/{receipt_id}",
    operation_id="getChildReceipt",
    openapi_extra=allow("guardian"),
    response_model=s.FamilyReceipt,
)
def get_child_receipt(ctx: Ctx, student_id: UUID, receipt_id: UUID) -> object:
    """One receipt."""
    return money.receipt(ctx, student_id, receipt_id)


@router.get(
    CHILD + "/receipts/{receipt_id}/file",
    operation_id="downloadChildReceipt",
    openapi_extra=allow("guardian"),
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
def download_child_receipt(ctx: Ctx, student_id: UUID, receipt_id: UUID) -> Response:
    """The receipt as a PDF file."""
    return download(money.receipt_file(ctx, student_id, receipt_id), pdf.TYPE, "receipt.pdf")
