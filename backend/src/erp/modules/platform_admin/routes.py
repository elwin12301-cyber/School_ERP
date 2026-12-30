from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Query, status
from pydantic import EmailStr, StringConstraints

from erp.core import idempotency, paging
from erp.core.request_context import Context, Ctx, allow, secure_router
from erp.core.schemas import Input, Language, Name, Output, ReasonInput, TimeZone, Username
from erp.core.tenancy import organization_context
from erp.modules.access import public as access
from erp.modules.identity import public as identity
from erp.modules.organizations import public as organizations
from erp.modules.platform_admin import onboarding, suspension

router = secure_router("Platform")
ORGANIZATIONS = allow("platform.organizations")
OrganizationStatus = Literal["active", "suspended"]


class FirstAdministrator(Input):
    full_name: Name
    username: Username
    email: EmailStr


class OrganizationOnboard(Input):
    name: Name
    slug: Annotated[
        str,
        StringConstraints(min_length=3, max_length=40, pattern=r"^[a-z0-9](?:[a-z0-9-]*[a-z0-9])$"),
    ]
    school_name: Name
    campus_name: Name
    default_language: Language = "en"
    time_zone: TimeZone = "Asia/Kolkata"
    administrator: FirstAdministrator


class PlatformSchool(Output):
    id: UUID
    name: str
    status: str


class PlatformAdministrator(Output):
    id: UUID
    full_name: str
    email: str | None
    status: str


class PlatformOrganization(Output):
    id: UUID
    slug: str
    name: str
    status: OrganizationStatus
    status_reason: str | None
    created_at: datetime
    schools: list[PlatformSchool]
    administrators: list[PlatformAdministrator]


class PlatformOrganizationPage(Output):
    items: list[PlatformOrganization]
    next_cursor: str | None


def describe(ctx: Context, row: organizations.OrganizationSummary) -> PlatformOrganization:
    """Only what FR-010 permits: details, status and administrator contacts."""
    db = ctx.platform
    with organization_context(db, row.id):
        schools = [PlatformSchool.model_validate(s) for s in organizations.school_summaries(db)]
        people = identity.get_users(db, access.administrators(db)).values()
        administrators = [PlatformAdministrator.model_validate(p) for p in people]
    return PlatformOrganization.model_validate(
        {
            "id": row.id,
            "slug": row.slug,
            "name": row.name,
            "status": row.status,
            "status_reason": row.status_reason,
            "created_at": row.created_at,
            "schools": schools,
            "administrators": administrators,
        }
    )


def find(ctx: Context, organization_id: UUID) -> PlatformOrganization:
    return describe(ctx, organizations.get_customer(ctx.platform, organization_id))


@router.get(
    "/platform/organizations", operation_id="listOrganizations", openapi_extra=ORGANIZATIONS
)
def list_organizations(
    ctx: Ctx,
    q: Annotated[str | None, Query(max_length=200)] = None,
    status: OrganizationStatus | None = None,
    cursor: paging.Cursor = None,
    limit: paging.Limit = 50,
) -> PlatformOrganizationPage:
    rows, following = organizations.list_customers(ctx.platform, q, status, cursor, limit)
    return PlatformOrganizationPage(items=[describe(ctx, r) for r in rows], next_cursor=following)


@router.post(
    "/platform/organizations",
    operation_id="onboardOrganization",
    openapi_extra=ORGANIZATIONS,
    status_code=status.HTTP_201_CREATED,
)
def onboard_organization(
    ctx: Ctx, body: OrganizationOnboard, idempotency_key: idempotency.IdempotencyKey = None
) -> PlatformOrganization:
    content = body.model_dump(mode="json")
    operation = "onboardOrganization"
    organization_id = idempotency.previous(ctx.platform, operation, idempotency_key, content)
    if organization_id is None:
        new = onboarding.NewCustomer(
            name=body.name,
            slug=body.slug,
            school_name=body.school_name,
            campus_name=body.campus_name,
            language=body.default_language,
            time_zone=body.time_zone,
            admin_name=body.administrator.full_name,
            admin_username=body.administrator.username,
            admin_email=body.administrator.email,
        )
        organization_id = onboarding.onboard(ctx, new)
        idempotency.remember(ctx.platform, operation, idempotency_key, content, organization_id)
    return find(ctx, organization_id)


@router.get(
    "/platform/organizations/{organization_id}",
    operation_id="getPlatformOrganization",
    openapi_extra=ORGANIZATIONS,
)
def get_platform_organization(ctx: Ctx, organization_id: UUID) -> PlatformOrganization:
    return find(ctx, organization_id)


@router.post(
    "/platform/organizations/{organization_id}/invitation",
    operation_id="resendAdministratorInvitation",
    openapi_extra=ORGANIZATIONS,
    status_code=status.HTTP_202_ACCEPTED,
)
def resend_administrator_invitation(ctx: Ctx, organization_id: UUID) -> None:
    onboarding.resend_invitation(ctx, organization_id)


@router.post(
    "/platform/organizations/{organization_id}/suspend",
    operation_id="suspendOrganization",
    openapi_extra=ORGANIZATIONS,
)
def suspend_organization(
    ctx: Ctx, organization_id: UUID, body: ReasonInput
) -> PlatformOrganization:
    suspension.set_organization_status(ctx, organization_id, "suspended", body.reason)
    return find(ctx, organization_id)


@router.post(
    "/platform/organizations/{organization_id}/reactivate",
    operation_id="reactivateOrganization",
    openapi_extra=ORGANIZATIONS,
)
def reactivate_organization(
    ctx: Ctx, organization_id: UUID, body: ReasonInput
) -> PlatformOrganization:
    suspension.set_organization_status(ctx, organization_id, "active", body.reason)
    return find(ctx, organization_id)


@router.post(
    "/platform/organizations/{organization_id}/schools/{school_id}/suspend",
    operation_id="suspendSchool",
    openapi_extra=ORGANIZATIONS,
)
def suspend_school(
    ctx: Ctx, organization_id: UUID, school_id: UUID, body: ReasonInput
) -> PlatformOrganization:
    suspension.set_school_status(ctx, organization_id, school_id, True, body.reason)
    return find(ctx, organization_id)


@router.post(
    "/platform/organizations/{organization_id}/schools/{school_id}/reactivate",
    operation_id="reactivateSchool",
    openapi_extra=ORGANIZATIONS,
)
def reactivate_school(
    ctx: Ctx, organization_id: UUID, school_id: UUID, body: ReasonInput
) -> PlatformOrganization:
    suspension.set_school_status(ctx, organization_id, school_id, False, body.reason)
    return find(ctx, organization_id)


@router.post(
    "/platform/organizations/{organization_id}/users/{user_id}/reset-mfa",
    operation_id="resetSoleAdministratorMfa",
    openapi_extra=allow("platform.reset_access"),
    status_code=status.HTTP_204_NO_CONTENT,
)
def reset_sole_administrator_mfa(
    ctx: Ctx, organization_id: UUID, user_id: UUID, body: ReasonInput
) -> None:
    suspension.reset_sole_administrator_mfa(ctx, organization_id, user_id, body.reason)
