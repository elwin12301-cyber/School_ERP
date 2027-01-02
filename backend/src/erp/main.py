"""API entry point."""

import logging as std_logging
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from starlette.exceptions import HTTPException

from erp.adapters.payments import invented
from erp.core import logging
from erp.core.database import engine
from erp.core.errors import AppError, messages
from erp.core.request_context import delete_cookie, new_request_id
from erp.core.settings import get_settings
from erp.modules.academics import routes_catalogue, routes_sections, routes_teaching, routes_years
from erp.modules.access import routes as access_routes
from erp.modules.admissions import routes_applications as admission_applications
from erp.modules.admissions import routes_deciding as admission_deciding
from erp.modules.admissions import routes_enquiries as admission_enquiries
from erp.modules.admissions import routes_fees as admission_fees
from erp.modules.admissions import routes_public as admission_public
from erp.modules.admissions import routes_reports as admission_reports
from erp.modules.admissions import routes_setup as admission_setup
from erp.modules.admissions import routes_steps as admission_steps
from erp.modules.attendance import registration as attendance_registration  # noqa: F401
from erp.modules.attendance import routes_overview, routes_registers, routes_school_days
from erp.modules.audit import routes as audit_routes
from erp.modules.communication import (
    routes_circulars as comm_circulars,
)
from erp.modules.communication import routes_news as comm_news
from erp.modules.communication import routes_setup as comm_setup
from erp.modules.communication import routes_threads as comm_threads
from erp.modules.exams import registration as exam_registration  # noqa: F401
from erp.modules.exams import routes_marks as exam_marks
from erp.modules.exams import routes_results as exam_results
from erp.modules.exams import routes_setup as exam_setup
from erp.modules.fees import registration as fee_registration  # noqa: F401
from erp.modules.fees import routes_accounts as fee_accounts
from erp.modules.fees import routes_reports as fee_reports
from erp.modules.fees import routes_setup as fee_setup
from erp.modules.hr import routes_attendance as hr_attendance
from erp.modules.hr import routes_leave as hr_leave
from erp.modules.hr import routes_leaving as hr_leaving
from erp.modules.hr import routes_payroll as hr_payroll
from erp.modules.hr import routes_records as hr_records
from erp.modules.hr import routes_reports as hr_reports
from erp.modules.hr import routes_settings as hr_settings
from erp.modules.identity import (
    routes_account,
    routes_google,
    routes_login,
    routes_security,
    routes_users,
)
from erp.modules.library import api as library_api
from erp.modules.organizations import routes as organization_routes
from erp.modules.payments import jobs as payment_jobs  # noqa: F401  sends refunds for fees
from erp.modules.payments import routes_applicant as payments_applicant
from erp.modules.payments import routes_provider as payments_provider
from erp.modules.payments import routes_staff as payments_staff
from erp.modules.platform_admin import routes as platform_routes
from erp.modules.portal import routes_access as portal_access
from erp.modules.portal import routes_family as portal_family
from erp.modules.students import (
    registration,  # noqa: F401  answers the questions of academics
    routes_admissions,
    routes_documents,
    routes_imports,
    routes_people,
    routes_places,
    routes_settings,
)
from erp.modules.transport import api_fleet as transport_fleet
from erp.modules.transport import api_planning as transport_planning
from erp.modules.transport import api_trips as transport_trips

log = std_logging.getLogger("erp.api")

ROUTERS = (
    comm_setup.router,
    comm_circulars.router,
    comm_news.staff_router,
    comm_news.family_router,
    comm_threads.router,
    comm_threads.family_router,
    transport_fleet.router,
    transport_planning.router,
    transport_trips.router,
    transport_trips.family_router,
    library_api.router,
    library_api.self_router,
    library_api.family_router,
    routes_login.router,
    routes_google.router,
    routes_account.router,
    routes_security.router,
    organization_routes.router,
    routes_users.router,
    access_routes.router,
    audit_routes.router,
    platform_routes.router,
    routes_years.router,
    routes_catalogue.router,
    routes_catalogue.in_year,
    routes_sections.router,
    routes_teaching.router,
    routes_people.router,
    routes_admissions.router,
    routes_places.router,
    routes_imports.router,
    routes_documents.router,
    routes_settings.router,
    routes_school_days.router,
    routes_registers.router,
    routes_overview.router,
    fee_setup.router,
    fee_accounts.router,
    fee_reports.router,
    exam_setup.router,
    exam_marks.router,
    exam_results.router,
    admission_setup.router,
    admission_public.router,
    admission_applications.router,
    admission_deciding.router,
    admission_fees.router,
    payments_staff.router,
    payments_provider.router,
    payments_applicant.router,
    admission_steps.router,
    admission_enquiries.router,
    admission_enquiries.public,
    admission_reports.router,
    hr_settings.router,
    hr_records.router,
    hr_reports.router,
    hr_leave.router,
    hr_leaving.router,
    hr_attendance.router,
    hr_payroll.router,
    portal_access.router,
    portal_family.router,
)


def error_response(request: Request, error: AppError) -> JSONResponse:
    texts = messages("en", "errors")
    response = JSONResponse(
        {
            "code": error.code,
            "message": texts.get(error.code, texts["server_error"]),
            "request_id": getattr(request.state, "request_id", ""),
            "fields": error.fields,
        },
        status_code=error.status,
    )
    if error.clear_cookie:
        delete_cookie(response)
    return response


def create_app() -> FastAPI:
    settings = get_settings()
    logging.configure(settings.log_level)
    development = settings.environment != "production"
    app = FastAPI(
        title="School ERP API",
        docs_url="/api/docs" if development else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if development else None,
    )
    for router in ROUTERS:
        app.include_router(router, prefix="/api/v1")
    if development:
        app.include_router(invented.page)

    @app.middleware("http")
    async def finish_response(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request.state.request_id = new_request_id()
        token = logging.log_context.set({"request_id": request.state.request_id})
        try:
            try:
                response = await call_next(request)
            except Exception:
                log.exception("unhandled error")
                response = error_response(request, AppError(500, "server_error"))
            response.headers["X-Request-ID"] = request.state.request_id
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers.setdefault("Cache-Control", "no-store")
            response.headers["Referrer-Policy"] = "no-referrer"
            if settings.public_scheme == "https":
                response.headers["Strict-Transport-Security"] = "max-age=31536000"
            return response
        finally:
            logging.log_context.reset(token)

    @app.exception_handler(AppError)
    async def app_error(request: Request, error: AppError) -> JSONResponse:
        return error_response(request, error)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException) -> JSONResponse:
        code = "not_found" if error.status_code in (404, 405) else "invalid"
        return error_response(request, AppError(error.status_code, code))

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
        # Field names and reasons only. The submitted values may be secrets.
        fields = {".".join(str(p) for p in e["loc"][1:]): e["type"] for e in error.errors()}
        return error_response(request, AppError(422, "invalid", fields=fields))

    @app.get("/api/health", include_in_schema=False)
    def health() -> dict[str, str]:
        with engine("app").connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"status": "ok"}

    return app
