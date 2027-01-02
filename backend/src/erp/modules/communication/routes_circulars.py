"""Circulars and alerts. See contracts/openapi.yaml."""

from typing import Annotated
from uuid import UUID

from fastapi import File, Response, UploadFile

from erp.core.paging import Cursor
from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.communication import circulars
from erp.modules.communication import schemas as s
from erp.modules.students.public import download

router = secure_router("Circulars")
LIST = "/comm/schools/{school_id}/circulars"
ONE = "/comm/circulars/{circular_id}"
Upload = Annotated[UploadFile, File()]


@router.get(
    LIST,
    operation_id="listCirculars",
    openapi_extra=allow("session"),
    response_model=s.CircularPage,
)
def list_circulars(ctx: Ctx, school_id: UUID, cursor: Cursor = None) -> object:
    """Circulars the person may see."""
    return circulars.listing(ctx, school_id, cursor)


@router.post(
    LIST, operation_id="writeCircular", openapi_extra=allow("session"), response_model=s.Circular
)
def write_circular(ctx: Ctx, school_id: UUID, body: s.CircularWrite) -> object:
    """Write a draft."""
    return circulars.write(ctx, school_id, body)


@router.post(
    "/comm/schools/{school_id}/circular-count",
    operation_id="countCircularAudience",
    openapi_extra=allow("session"),
    response_model=s.Count,
)
def count_circular_audience(ctx: Ctx, school_id: UUID, body: s.Audience) -> object:
    """Who would be reached."""
    return circulars.count(ctx, school_id, body)


@router.get(
    ONE, operation_id="getCircular", openapi_extra=allow("session"), response_model=s.Circular
)
def get_circular(ctx: Ctx, circular_id: UUID) -> object:
    """One circular."""
    return circulars.get(ctx, circular_id)


@router.patch(
    ONE, operation_id="changeCircular", openapi_extra=allow("session"), response_model=s.Circular
)
def change_circular(ctx: Ctx, circular_id: UUID, body: s.CircularChange) -> object:
    """Change a draft."""
    return circulars.change(ctx, circular_id, body)


@router.put(
    ONE + "/file",
    operation_id="attachCircularFile",
    openapi_extra=allow("session", large=True),
    response_model=s.Circular,
)
def attach_circular_file(ctx: Ctx, circular_id: UUID, file: Upload) -> object:
    """Attach a file."""
    return circulars.attach(ctx, circular_id, file.file.read(circulars.MAX_BYTES + 1))


@router.get(
    ONE + "/file",
    operation_id="downloadCircularFile",
    openapi_extra=allow("session"),
    response_class=Response,
    responses={200: {"content": {"application/octet-stream": {}}}},
)
def download_circular_file(ctx: Ctx, circular_id: UUID) -> Response:
    """The file."""
    return download(*circulars.download(ctx, circular_id))


@router.post(
    ONE + "/send",
    operation_id="sendCircular",
    openapi_extra=allow("session"),
    response_model=s.Circular,
)
def send_circular(ctx: Ctx, circular_id: UUID, body: s.VersionOnly) -> object:
    """Send, or ask for approval."""
    return circulars.send(ctx, circular_id, body.version)


@router.post(
    ONE + "/approve",
    operation_id="approveCircular",
    openapi_extra=allow("circular.send"),
    response_model=s.Circular,
)
def approve_circular(ctx: Ctx, circular_id: UUID, body: s.VersionOnly) -> object:
    """Approve and send."""
    return circulars.approve(ctx, circular_id, body.version)


@router.post(
    ONE + "/withdraw",
    operation_id="withdrawCircular",
    openapi_extra=allow("session"),
    response_model=s.Circular,
)
def withdraw_circular(ctx: Ctx, circular_id: UUID, body: s.Withdraw) -> object:
    """Withdraw."""
    return circulars.withdraw(ctx, circular_id, body.version, body.reason)


@router.get(
    ONE + "/reached",
    operation_id="listCircularReached",
    openapi_extra=allow("session"),
    response_model=s.ReachedPage,
)
def list_circular_reached(
    ctx: Ctx, circular_id: UUID, cursor: Cursor = None, unreached: bool = False
) -> object:
    """Who was reached."""
    return circulars.reached(ctx, circular_id, cursor, unreached)
