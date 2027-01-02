"""Checks made on every request, in the order given in plan.md.

A route is refused unless it declares `x-permission`. Work is committed before the response is sent,
so a failed save can never look like success.
"""

import asyncio
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Annotated, Any
from uuid import UUID, uuid7
from weakref import WeakKeyDictionary

from fastapi import APIRouter, Depends, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from erp.core.errors import AppError
from erp.core.logging import log_context
from erp.core.settings import get_settings
from erp.core.tenancy import open_session, set_organization, tenant_transaction
from erp.modules.access import public as access
from erp.modules.audit.public import Actor, ActorType, Event, record
from erp.modules.identity import public as identity
from erp.modules.organizations import public as organizations

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
# The rules that are not permissions. Everything else names a permission of staff.
OPEN_ACCESS = {"public", "partial", "session", "guardian", "provider", "applicant"}
ORGANIZATION_FIELDS = {"organization_id", "organizationid", "tenant_id", "tenantid"}
ORGANIZATION_HEADERS = {"x-organization-id", "x-tenant-id"}
SLUG = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?")

APPLICANT_COOKIE = "erp_applicant"

# A family that gave an application number and its secret code has no account. The module that
# owns applications says which one a token opens, so the core does not depend on it.
ApplicantReader = Callable[[Session, str], UUID | None]
_applicant_readers: list[ApplicantReader] = []


def register_applicant_reader(reader: ApplicantReader) -> None:
    _applicant_readers.append(reader)


UNIQUE_CODES = {
    "uq_organizations_slug": "address_taken",
    "uq_users_username": "username_taken",
    "uq_users_email": "email_taken",
    "uq_schools_organization_id_name": "name_taken",
    "uq_campuses_organization_id_school_id_name": "name_taken",
    "uq_roles_organization_id_name": "name_taken",
    "fk_exams_organization_id_term_id": "in_use",
    "uq_role_assignments_grant": "already_assigned",
    "uq_google_links_organization_id_google_sub": "google_already_linked",
    **dict.fromkeys(
        (
            "uq_academic_years_name",
            "uq_terms_name",
            "uq_school_boards_name",
            "uq_classes_name",
            "uq_subjects_name",
            "uq_subjects_code",
            "uq_subject_combinations_name",
            "uq_sections_name",
        ),
        "name_taken",
    ),
    **dict.fromkeys(
        (
            "ex_academic_years_dates",
            "ex_terms_dates",
            "ex_teacher_assignments_class",
            "ex_teacher_assignments_subject",
        ),
        "dates_overlap",
    ),
    "uq_academic_years_current": "changed",
    "uq_houses_name": "name_taken",
    "uq_consent_purposes_name": "name_taken",
    "uq_admissions_number": "number_used",
    "uq_admissions_certificate": "number_used",
    "pk_admission_numbers": "number_used",
    "uq_guardian_links": "already_assigned",
    "uq_guardian_links_main": "changed",
    "uq_admissions_latest": "changed",
    "ex_admissions_dates": "dates_overlap",
    "ex_enrolments_place": "has_place",
    "ex_enrolments_roll": "roll_number_taken",
    "uq_registers_day": "changed",
    "ex_leaves_dates": "leave_overlaps",
    "uq_fee_heads_name": "name_taken",
    "uq_concession_kinds_name": "name_taken",
    "uq_fee_entries_charge": "balance_changed",
    "uq_fee_entries_reverses": "already_decided",
    "uq_day_closings_day": "day_closed",
    "uq_staff_number": "number_used",
    "uq_staff_account": "already_assigned",
    "uq_leave_types_name": "name_taken",
    "uq_salary_parts_name": "name_taken",
    "uq_letters_number": "number_used",
    "uq_attendance_months": "month_closed",
    "uq_payroll_months": "changed",
    "uq_slips_person": "changed",
    "uq_leave_entries_grant": "changed",
    "pk_cheque_results": "already_decided",
    **dict.fromkeys(
        (
            "uq_grading_scales_name",
            "uq_grade_bands_grade",
            "uq_co_scholastic_areas_name",
            "uq_exams_name",
            "uq_exam_parts_name",
        ),
        "name_taken",
    ),
    "uq_mark_sheets_sheet": "changed",
    "uq_student_assessments_period": "changed",
    "uq_result_corrections_waiting": "correction_waiting",
    "uq_report_cards_revision": "changed",
    "uq_portal_access": "changed",
    "ex_portal_access_account": "changed",
    "uq_portal_notices_number": "changed",
    "pk_result_releases": "changed",
    "uq_payment_accounts_current": "changed",
    "pk_payment_settings": "changed",
}


@dataclass
class Context:
    db: Session
    request: Request | None  # None in background work
    request_id: str
    ip: str
    operation: str
    organization: organizations.OrganizationInfo
    label: str | None = None  # who acts when no person does, such as the payment provider
    session: identity.SessionInfo | None = None
    applicant_id: UUID | None = None  # the one application an `applicant` session opens
    current_user: identity.UserInfo | None = None
    grants: access.Grants = field(default_factory=access.Grants)
    platform_db: Session | None = None
    new_token: str | None = None
    end_cookie: bool = False
    cookies: dict[str, tuple[str, int]] = field(default_factory=dict)  # name: value, seconds

    @property
    def user(self) -> identity.UserInfo:
        if self.current_user is None:
            raise AppError(401, "not_signed_in")
        return self.current_user

    @property
    def signed_in(self) -> identity.SessionInfo:
        if self.session is None:
            raise AppError(401, "not_signed_in")
        return self.session

    @property
    def user_agent(self) -> str:
        return self.request.headers.get("user-agent", "")[:500] if self.request else ""

    @property
    def sent_cookies(self) -> dict[str, str]:
        return self.request.cookies if self.request else {}

    @property
    def actor(self) -> Actor:
        user = self.current_user
        if self.label:
            return Actor("system", self.label, None, None, self.request_id)
        if user is None:
            return Actor("anonymous", "Not signed in", None, self.ip, self.request_id)
        kind: ActorType = "platform" if self.organization.is_platform else "user"
        return Actor(kind, user.full_name, user.id, self.ip, self.request_id)

    @property
    def platform(self) -> Session:
        """The restricted connection for platform administration."""
        if self.platform_db is None:
            raise RuntimeError("not a platform operation")
        return self.platform_db

    @property
    def steps(self) -> list[str]:
        return identity.required_steps(self.db, self.signed_in, self.user, self.grants)

    def record(self, event: Event) -> None:
        record(self.db, self.actor, event)

    def require_complete(self) -> None:
        steps = self.steps
        if self.signed_in.stage != "full" or steps:
            # The step lets the web application show the right screen after a reload.
            fields = {"step": steps[0]} if steps else {}
            raise AppError(403, "sign_in_incomplete", fields=fields)

    def require_confirmation(self) -> None:
        """Sensitive account changes need proof of identity from the last 10 minutes (FR-024)."""
        if not self.signed_in.recently_confirmed:
            raise AppError(403, "reauthentication_required")

    def finish(self, *, commit: bool) -> None:
        for db in (self.platform_db, self.db):
            if db is not None:
                if commit:
                    db.commit()
                else:
                    db.rollback()

    def close(self) -> None:
        for db in (self.platform_db, self.db):
            if db is not None:
                db.close()


def background_context(db: Session, user_id: UUID, operation: str) -> Context:
    """Work queued by a person, done with the permissions they have now."""
    ctx = Context(db, None, "", "", operation, organizations.current(db))
    ctx.current_user = identity.get_users(db, [user_id])[user_id]
    if identity.active_ids(db, [user_id]):
        ctx.grants = access.load_grants(db, user_id)
    return ctx


def unattended_context(db: Session, operation: str, label: str) -> Context:
    """Work that no person asked for. It has no grants, so only code made for it can use it."""
    ctx = Context(db, None, "", "", operation, organizations.current(db), label)
    ctx.grants = access.Grants(hierarchy=organizations.hierarchy(db))  # names, but no permission
    return ctx


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def slug_of(host: str) -> str | None:
    suffix = "." + get_settings().base_host
    slug = host.removesuffix(suffix)
    return slug if slug != host and SLUG.fullmatch(slug) else None


def supplied_organization(request: Request) -> bool:
    return any(k.lower() in ORGANIZATION_FIELDS for k in request.query_params) or any(
        k in ORGANIZATION_HEADERS for k in request.headers
    )


def open_context(request: Request, access_rule: str, operation: str, auth_host: bool) -> Context:
    settings = get_settings()
    host = request.headers.get("host", "").lower()
    ctx: Context | None = None
    db = open_session()
    try:
        db.begin()
        cookie = request.cookies.get(settings.cookie_name)
        if auth_host:
            if host != settings.auth_host:
                raise AppError(404, "not_found")
            # Google returns here for every customer. The handler finds the organization from the
            # single-use state value, and nothing is signed in on this address.
            platform = organizations.PLATFORM_ID
            set_organization(db, platform)
            return Context(
                db=db,
                request=request,
                request_id=request.state.request_id,
                ip=client_ip(request),
                operation=operation,
                organization=organizations.current(db),
            )

        slug = slug_of(host)
        organization_id = organizations.find_by_slug(db, slug) if slug else None
        if organization_id is None:
            raise AppError(404, "unknown_address")

        if access_rule == "provider":
            # Sent by a payment provider, which has no session and no fixed address. Nothing is
            # believed before the handler has proved it. Also received while suspended, because
            # the money has already moved (research R12).
            set_organization(db, organization_id)
            log_context.set({**(log_context.get() or {}), "organization_id": organization_id})
            return Context(
                db=db,
                request=request,
                request_id=request.state.request_id,
                ip=client_ip(request),
                operation=operation,
                organization=organizations.current(db),
                label="Payment provider",
            )

        # The session decides the organization; the address only has to agree with it.
        if cookie:
            session_organization = identity.organization_of(db, cookie)
            if session_organization is not None and session_organization != organization_id:
                set_organization(db, session_organization)
                found = identity.load_session(db, cookie, organizations.current(db))
                actor = Actor("anonymous", "Not signed in", None, client_ip(request))
                if found:
                    actor = Actor("user", found[1].full_name, found[1].id, client_ip(request))
                record(
                    db,
                    actor,
                    Event("isolation.address_mismatch", "denied", new={"operation": operation}),
                )
                db.commit()
                raise AppError(401, "not_signed_in", clear_cookie=True)

        set_organization(db, organization_id)
        ctx = Context(
            db=db,
            request=request,
            request_id=request.state.request_id,
            ip=client_ip(request),
            operation=operation,
            organization=organizations.current(db),
        )
        log_context.set({**(log_context.get() or {}), "organization_id": organization_id})

        if cookie and (found := identity.load_session(db, cookie, ctx.organization)):
            ctx.session, ctx.current_user = found
            ctx.grants = access.load_grants(db, ctx.user.id)
            log_context.set({**(log_context.get() or {}), "user_id": ctx.user.id})

        if request.method not in SAFE_METHODS:
            origin = request.headers.get("origin")
            if origin != settings.origin(host):
                raise refuse_and_record(ctx, "isolation.origin_mismatch", 403, "origin_mismatch")
        platform_rule = access_rule.startswith("platform.")
        if not platform_rule and supplied_organization(request):
            raise refuse_and_record(ctx, "isolation.organization_supplied", 422, "invalid")

        if ctx.organization.status == "suspended":
            raise AppError(403, "organization_suspended")
        if access_rule == "public":
            return ctx
        if access_rule == "applicant":
            # A staff or guardian session opens nothing here.
            token = request.cookies.get(APPLICANT_COOKIE)
            if token and _applicant_readers:
                ctx.applicant_id = _applicant_readers[0](db, token)
            if ctx.applicant_id is None:
                raise AppError(401, "not_signed_in")
            # Names of schools, and no permission, whoever else is signed in on this browser.
            ctx.grants = access.Grants(hierarchy=organizations.hierarchy(db))
            return ctx
        if ctx.session is None:
            raise AppError(401, "not_signed_in", clear_cookie=bool(cookie))
        if access_rule == "partial":
            return ctx
        ctx.require_complete()
        if platform_rule and not ctx.organization.is_platform:
            raise AppError(404, "not_found")
        if access_rule == "guardian":
            if ctx.user.kind != "guardian":
                raise access.denied("guardian", operation=operation)
            return ctx
        if access_rule != "session" and not ctx.grants.has(access_rule):
            raise access.denied(access_rule, operation=operation)
        if platform_rule:
            ctx.platform_db = open_session("platform")
            ctx.platform_db.begin()
            set_organization(ctx.platform_db, ctx.organization.id)
        return ctx
    except AppError as error:
        db.rollback()
        db.close()
        save_event(error, ctx)
        raise
    except BaseException:
        db.close()
        raise


def refuse_and_record(ctx: Context, action: str, status: int, code: str) -> AppError:
    return AppError(status, code, event=Event(action, "denied", new={"operation": ctx.operation}))


def save_event(error: AppError, ctx: Context | None) -> None:
    """Record a refusal separately, because the refused request's own work is rolled back."""
    if error.event is not None and ctx is not None:
        with tenant_transaction(ctx.organization.id) as db:
            record(db, ctx.actor, error.event)


_places: WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore] = WeakKeyDictionary()


_uploads: WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore] = WeakKeyDictionary()
MAX_BODY = 2 * 1024 * 1024
MAX_LARGE_BODY = 11 * 1024 * 1024  # a file of 10 MB and the form around it
LARGE_UPLOADS = 4


def large_upload() -> asyncio.Semaphore:
    """Large files are held in memory, so only a few are read at the same time."""
    loop = asyncio.get_running_loop()
    if loop not in _uploads:
        _uploads[loop] = asyncio.Semaphore(LARGE_UPLOADS)
    return _uploads[loop]


async def read_body(request: Request, limit: int) -> None:
    """Read the whole body before taking a database place, so a slow sender cannot hold one."""
    announced = request.headers.get("content-length", "")
    if announced.isdigit() and int(announced) > limit:
        raise AppError(413, "file_refused", fields={"file": "too_large"})
    if len(await request.body()) > limit:
        raise AppError(413, "file_refused", fields={"file": "too_large"})


def database_place() -> asyncio.Semaphore:
    """Lets in only as many requests as there are database connections.

    The others wait here without a thread. If they waited for a connection instead, they could take
    every thread, and requests that hold a connection would have none left to finish with.
    """
    loop = asyncio.get_running_loop()
    if loop not in _places:
        _places[loop] = asyncio.Semaphore(get_settings().db_pool_size)
    return _places[loop]


class SecureRoute(APIRoute):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        extra = self.openapi_extra or {}
        rule = extra.get("x-permission")
        if not rule:
            raise RuntimeError(f"{self.path} does not declare x-permission")
        self.access_rule: str = rule

    def get_route_handler(self) -> Callable[[Request], Awaitable[Response]]:  # type: ignore[override]
        original = super().get_route_handler()
        rule = (self.openapi_extra or {}).get("x-permission", "")
        operation = self.operation_id or self.name
        auth_host = operation == "googleCallback"

        large = bool((self.openapi_extra or {}).get("x-large"))

        async def handle(request: Request) -> Response:
            if not large:
                await read_body(request, MAX_BODY)
                async with database_place():
                    return await handle_admitted(request)
            async with large_upload():
                await read_body(request, MAX_LARGE_BODY)
                async with database_place():
                    return await handle_admitted(request)

        async def handle_admitted(request: Request) -> Response:
            log_context.set({**(log_context.get() or {}), "operation": operation})
            ctx = await run_in_threadpool(open_context, request, rule, operation, auth_host)
            request.state.context = ctx
            try:
                response = await original(request)
                await run_in_threadpool(ctx.finish, commit=True)
            except AppError as error:
                await run_in_threadpool(ctx.finish, commit=error.keep)
                await run_in_threadpool(save_event, error, ctx)
                raise
            except RequestValidationError as error:
                await run_in_threadpool(ctx.finish, commit=False)
                if not rule.startswith("platform.") and any(
                    e["type"] == "extra_forbidden"
                    and str(e["loc"][-1]).lower() in ORGANIZATION_FIELDS
                    for e in error.errors()
                ):
                    refusal = refuse_and_record(
                        ctx, "isolation.organization_supplied", 422, "invalid"
                    )
                    await run_in_threadpool(save_event, refusal, ctx)
                raise
            except IntegrityError as error:
                await run_in_threadpool(ctx.finish, commit=False)
                name = getattr(getattr(error.orig, "diag", None), "constraint_name", None) or ""
                if request.method == "DELETE" and name.startswith("fk_"):
                    raise AppError(409, "in_use") from None
                raise AppError(409, UNIQUE_CODES.get(name, "conflict")) from None
            finally:
                await run_in_threadpool(ctx.close)
            apply_cookie(response, ctx)
            return response

        return handle


def apply_cookie(response: Response, ctx: Context) -> None:
    settings = get_settings()
    if ctx.new_token:
        response.set_cookie(
            settings.cookie_name,
            ctx.new_token,
            max_age=ctx.organization.max_session_minutes * 60,
            path="/",
            secure=settings.cookie_secure,
            httponly=True,
            samesite="lax",
        )
    elif ctx.end_cookie:
        delete_cookie(response)
    for name, (value, seconds) in ctx.cookies.items():
        response.set_cookie(
            name,
            value,
            max_age=seconds,
            path="/",
            secure=settings.cookie_secure,
            httponly=True,
            samesite="lax",
        )


def delete_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        settings.cookie_name,
        path="/",
        secure=settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )


def secure_router(tag: str) -> APIRouter:
    return APIRouter(route_class=SecureRoute, tags=[tag])


def allow(rule: str, *, large: bool = False) -> dict[str, Any]:
    """Declare who may call an operation: a rule of OPEN_ACCESS or a permission code.

    `large` operations accept files of up to 10 MB.
    """
    return {"x-permission": rule, **({"x-large": True} if large else {})}


def _get_context(request: Request) -> Context:
    ctx: Context = request.state.context
    return ctx


Ctx = Annotated[Context, Depends(_get_context)]


def new_request_id() -> str:
    return uuid7().hex


__all__ = ["UUID", "Context", "Ctx", "allow", "delete_cookie", "new_request_id", "secure_router"]
