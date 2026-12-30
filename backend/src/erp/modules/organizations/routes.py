import re
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import File, Response, UploadFile, status
from pydantic import AfterValidator, Field, StringConstraints

from erp.adapters import storage
from erp.core import idempotency
from erp.core.errors import not_found
from erp.core.request_context import Ctx, allow, secure_router
from erp.core.schemas import Input, Language, Name, Output, TimeZone
from erp.modules.organizations import service
from erp.modules.organizations.models import Campus, Organization, School

router = secure_router("Organization")
ActiveStatus = Literal["active", "inactive"]
DOMAIN = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}")


def _domain(value: str) -> str:
    value = value.strip().lower()
    if not DOMAIN.fullmatch(value):
        raise ValueError("not a domain")
    return value


Domain = Annotated[str, AfterValidator(_domain)]
Location = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]


class OrganizationOut(Output):
    id: UUID
    slug: str
    name: str
    status: Literal["active", "suspended"]
    logo_url: str | None
    default_language: str
    time_zone: str
    google_enabled: bool
    google_domains: list[str]
    idle_minutes: int
    max_session_minutes: int


class OrganizationUpdate(Input):
    name: Name | None = None
    default_language: Language | None = None
    time_zone: TimeZone | None = None
    google_enabled: bool | None = None
    google_domains: Annotated[list[Domain], Field(max_length=50)] | None = None
    idle_minutes: Annotated[int, Field(ge=5, le=60)] | None = None
    max_session_minutes: Annotated[int, Field(ge=30, le=720)] | None = None


class CampusOut(Output):
    id: UUID
    school_id: UUID
    name: str
    location: str | None
    status: ActiveStatus


class SchoolOut(Output):
    id: UUID
    name: str
    status: Literal["active", "suspended", "inactive"]
    campuses: list[CampusOut]


class SchoolCreate(Input):
    name: Name
    campus_name: Name
    campus_location: Location | None = None


class SchoolUpdate(Input):
    name: Name | None = None
    status: ActiveStatus | None = None


class CampusCreate(Input):
    name: Name
    location: Location | None = None


class CampusUpdate(Input):
    name: Name | None = None
    location: Location | None = None
    status: ActiveStatus | None = None


def describe(row: Organization) -> OrganizationOut:
    values: dict[str, Any] = {
        k: getattr(row, k) for k in OrganizationOut.model_fields if k != "logo_url"
    }
    values["logo_url"] = "/api/v1/organization/logo" if row.logo_file_key else None
    return OrganizationOut.model_validate(values)


def describe_school(school: School, campuses: list[Campus]) -> SchoolOut:
    return SchoolOut.model_validate(
        {
            "id": school.id,
            "name": school.name,
            "status": school.status,
            "campuses": [CampusOut.model_validate(c) for c in campuses],
        }
    )


@router.get(
    "/organization", operation_id="getOrganization", openapi_extra=allow("organization.view")
)
def get_organization(ctx: Ctx) -> OrganizationOut:
    return describe(service.organization(ctx))


@router.patch(
    "/organization",
    operation_id="updateOrganization",
    openapi_extra=allow("organization.update"),
)
def update_organization(ctx: Ctx, body: OrganizationUpdate) -> OrganizationOut:
    return describe(service.update_organization(ctx, body.model_dump(exclude_unset=True)))


@router.put(
    "/organization/logo",
    operation_id="uploadLogo",
    openapi_extra=allow("organization.update"),
)
def upload_logo(ctx: Ctx, file: Annotated[UploadFile, File()]) -> OrganizationOut:
    return describe(service.save_logo(ctx, file.file.read(service.MAX_LOGO_BYTES + 1)))


@router.get(
    "/organization/logo",
    operation_id="getLogo",
    openapi_extra=allow("public"),
    response_class=Response,
    responses={200: {"content": {"image/webp": {}}}},
)
def get_logo(ctx: Ctx) -> Response:
    key = ctx.organization.logo_file_key
    if key is None:
        raise not_found()
    data = storage.read(ctx.organization.id, key)
    return Response(
        data, media_type="image/webp", headers={"Cache-Control": "private, max-age=300"}
    )


@router.get("/schools", operation_id="listSchools", openapi_extra=allow("school.view"))
def list_schools(ctx: Ctx) -> list[SchoolOut]:
    return [describe_school(*item) for item in service.schools(ctx)]


@router.post(
    "/schools",
    operation_id="createSchool",
    openapi_extra=allow("school.manage"),
    status_code=status.HTTP_201_CREATED,
)
def create_school(
    ctx: Ctx, body: SchoolCreate, idempotency_key: idempotency.IdempotencyKey = None
) -> SchoolOut:
    content = body.model_dump(mode="json")
    school_id = idempotency.previous(ctx.db, "createSchool", idempotency_key, content)
    if school_id is None:
        school_id = service.add_school(ctx, body.name, body.campus_name, body.campus_location).id
        idempotency.remember(ctx.db, "createSchool", idempotency_key, content, school_id)
    return describe_school(*service.visible_school(ctx, school_id))


@router.patch(
    "/schools/{school_id}", operation_id="updateSchool", openapi_extra=allow("school.manage")
)
def update_school(ctx: Ctx, school_id: UUID, body: SchoolUpdate) -> SchoolOut:
    service.update_school(ctx, school_id, body.model_dump(exclude_unset=True))
    return describe_school(*service.visible_school(ctx, school_id))


@router.post(
    "/schools/{school_id}/campuses",
    operation_id="createCampus",
    openapi_extra=allow("campus.manage"),
    status_code=status.HTTP_201_CREATED,
)
def create_campus(ctx: Ctx, school_id: UUID, body: CampusCreate) -> CampusOut:
    return CampusOut.model_validate(service.add_campus(ctx, school_id, body.name, body.location))


@router.patch(
    "/campuses/{campus_id}", operation_id="updateCampus", openapi_extra=allow("campus.manage")
)
def update_campus(ctx: Ctx, campus_id: UUID, body: CampusUpdate) -> CampusOut:
    values = body.model_dump(exclude_unset=True)
    return CampusOut.model_validate(service.update_campus(ctx, campus_id, values))
