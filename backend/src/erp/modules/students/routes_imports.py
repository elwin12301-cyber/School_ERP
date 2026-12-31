"""Import and download. See contracts/openapi.yaml."""

from typing import Annotated
from uuid import UUID

from fastapi import File, Form, Response, UploadFile

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.students import exports, imports
from erp.modules.students import schemas as s
from erp.modules.students.files import SPREADSHEET, download

router = secure_router("Import and download")
Upload = Annotated[UploadFile, File()]
MAX_FILE = 10 * 1024 * 1024


@router.get(
    "/campuses/{campus_id}/student-imports/template",
    operation_id="getImportTemplate",
    openapi_extra=allow("student.import"),
    response_class=Response,
    responses={
        200: {"content": {"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": {}}}
    },
)
def get_import_template(ctx: Ctx, campus_id: UUID) -> Response:
    """The file to fill in."""
    return download(imports.template(ctx, campus_id), SPREADSHEET, "student-template.xlsx")


@router.get(
    "/campuses/{campus_id}/student-imports",
    operation_id="listImports",
    openapi_extra=allow("student.import"),
    response_model=list[s.ImportOut],
)
def list_imports(ctx: Ctx, campus_id: UUID) -> object:
    """Recent imports, newest first."""
    return imports.listing(ctx, campus_id)


@router.post(
    "/campuses/{campus_id}/student-imports",
    operation_id="startImport",
    openapi_extra=allow("student.import", large=True),
    status_code=201,
    response_model=s.ImportOut,
)
def start_import(
    ctx: Ctx, campus_id: UUID, file: Upload, year_id: Annotated[UUID, Form()]
) -> object:
    """Upload a file and check it in the background."""
    return imports.start(ctx, campus_id, year_id, file.filename or "", file.file.read(MAX_FILE + 1))


@router.get(
    "/student-imports/{import_id}",
    operation_id="getImport",
    openapi_extra=allow("student.import"),
    response_model=s.ImportOut,
)
def get_import(ctx: Ctx, import_id: UUID) -> object:
    """Progress, problems and proposed matches."""
    return imports.view(ctx, import_id)


@router.post(
    "/student-imports/{import_id}/confirm",
    operation_id="confirmImport",
    openapi_extra=allow("student.import"),
    response_model=s.ImportOut,
)
def confirm_import(ctx: Ctx, import_id: UUID, body: s.ImportConfirm) -> object:
    """Save everything in the file, in the background."""
    return imports.confirm(ctx, import_id, body)


@router.post(
    "/student-imports/{import_id}/cancel",
    operation_id="cancelImport",
    openapi_extra=allow("student.import"),
    status_code=204,
)
def cancel_import(ctx: Ctx, import_id: UUID) -> None:
    """Give up an import and delete its file."""
    imports.cancel(ctx, import_id)


@router.post(
    "/students/export",
    operation_id="exportStudents",
    openapi_extra=allow("student.export"),
    response_class=Response,
    responses={
        200: {"content": {"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": {}}}
    },
)
def export_students(ctx: Ctx, body: s.Export) -> Response:
    """Download a list, up to 10,000 students. Needs a recent confirmation of identity."""
    return download(exports.download(ctx, body), SPREADSHEET, "students.xlsx")
