"""Last working day and letters. See contracts/openapi.yaml."""

from uuid import UUID

from fastapi import Response

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.hr import leaving
from erp.modules.hr import schemas as s

router = secure_router("Staff leaving")
LEAVING = "/hr/staff/{staff_id}/leaving"
LETTERS = "/hr/staff/{staff_id}/letters"


@router.get(
    LEAVING, operation_id="getLeaving", openapi_extra=allow("hr.manage"), response_model=s.Leaving
)
def get_leaving(ctx: Ctx, staff_id: UUID) -> object:
    """What is still open for a person."""
    return leaving.view(ctx, staff_id)


@router.put(
    LEAVING, operation_id="saveLeaving", openapi_extra=allow("hr.manage"), response_model=s.Staff
)
def save_leaving(ctx: Ctx, staff_id: UUID, body: s.LeavingSave) -> object:
    """Set or take back the last working day."""
    return leaving.save(ctx, staff_id, body)


@router.get(
    LETTERS, operation_id="listLetters", openapi_extra=allow("hr.manage"), response_model=s.Letters
)
def list_letters(ctx: Ctx, staff_id: UUID) -> object:
    """Letters issued to a person."""
    return leaving.letters(ctx, staff_id)


@router.post(
    LETTERS, operation_id="makeLetter", openapi_extra=allow("hr.manage"), response_model=s.Letter
)
def make_letter(ctx: Ctx, staff_id: UUID, body: s.LetterMake) -> object:
    """Issue a letter."""
    return leaving.make(ctx, staff_id, body)


@router.get(
    "/hr/letters/{letter_id}/file",
    operation_id="downloadLetter",
    openapi_extra=allow("hr.manage"),
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
def download_letter(ctx: Ctx, letter_id: UUID) -> Response:
    """The letter as a file. The download is recorded."""
    data, name = leaving.download(ctx, letter_id)
    return Response(
        data,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{name}"',
            "Cache-Control": "no-store",
        },
    )
