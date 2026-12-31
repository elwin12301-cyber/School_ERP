"""Admissions, leaving and transfer. See contracts/openapi.yaml."""

from uuid import UUID

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.students import admissions
from erp.modules.students import schemas as s

router = secure_router("Admissions")


@router.get(
    "/schools/{school_id}/next-admission-number",
    operation_id="getNextAdmissionNumber",
    openapi_extra=allow("student.manage"),
    response_model=s.NextNumber,
)
def get_next_admission_number(ctx: Ctx, school_id: UUID) -> object:
    """The number that would be given now."""
    return admissions.next_number(ctx, school_id)


@router.patch(
    "/admissions/{admission_id}",
    operation_id="updateAdmission",
    openapi_extra=allow("student.manage"),
    response_model=s.Admission,
)
def update_admission(ctx: Ctx, admission_id: UUID, body: s.AdmissionUpdate) -> object:
    """Change number, joining date, campus or house."""
    return admissions.update(ctx, admission_id, body)


@router.post(
    "/admissions/{admission_id}/leaving",
    operation_id="recordLeaving",
    openapi_extra=allow("student.enrol"),
    response_model=s.Admission,
)
def record_leaving(ctx: Ctx, admission_id: UUID, body: s.Leaving) -> object:
    """Record the last day and reason."""
    return admissions.leave(ctx, admission_id, body)


@router.post(
    "/admissions/{admission_id}/leaving/cancel",
    operation_id="cancelLeaving",
    openapi_extra=allow("student.enrol"),
    response_model=s.Admission,
)
def cancel_leaving(ctx: Ctx, admission_id: UUID, body: s.LeavingCancel) -> object:
    """Undo a leaving recorded by mistake."""
    return admissions.cancel_leaving(ctx, admission_id, body)


@router.put(
    "/admissions/{admission_id}/transfer-certificate",
    operation_id="setTransferCertificate",
    openapi_extra=allow("student.enrol"),
    response_model=s.Admission,
)
def set_transfer_certificate(
    ctx: Ctx, admission_id: UUID, body: s.TransferCertificateInput
) -> object:
    """Record the certificate that the school issued."""
    return admissions.set_certificate(ctx, admission_id, body)


@router.post(
    "/students/{student_id}/admissions",
    operation_id="readmitStudent",
    openapi_extra=allow("student.enrol"),
    status_code=201,
    response_model=s.StudentOut,
)
def readmit_student(ctx: Ctx, student_id: UUID, body: s.Readmission) -> object:
    """A former student returns."""
    return admissions.readmit(ctx, student_id, body)


@router.post(
    "/students/{student_id}/transfer",
    operation_id="transferStudent",
    openapi_extra=allow("student.enrol"),
    response_model=s.StudentOut,
)
def transfer_student(ctx: Ctx, student_id: UUID, body: s.SchoolTransfer) -> object:
    """Move to another school of the organization."""
    return admissions.transfer(ctx, student_id, body)
