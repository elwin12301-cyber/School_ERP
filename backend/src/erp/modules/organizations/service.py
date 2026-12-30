"""Organization settings, schools and campuses (FR-005)."""

import io
from typing import Any
from uuid import UUID, uuid7

from PIL import Image, UnidentifiedImageError
from sqlalchemy import func, select

from erp.adapters import malware, storage
from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.access import public as access
from erp.modules.audit.public import Event, changes
from erp.modules.organizations.models import Campus, Organization, School

MAX_LOGO_BYTES = 1024 * 1024
MAX_LOGO_PIXELS = 25_000_000
SETTINGS = (
    "name",
    "default_language",
    "time_zone",
    "google_enabled",
    "google_domains",
    "idle_minutes",
    "max_session_minutes",
)


def organization(ctx: Context) -> Organization:
    return ctx.db.scalars(select(Organization).where(Organization.id == ctx.organization.id)).one()


def update_organization(ctx: Context, values: dict[str, Any]) -> Organization:
    access.require(ctx.grants, "organization.update", access.ORGANIZATION)
    row = organization(ctx)
    before = {k: getattr(row, k) for k in SETTINGS}
    for key, value in values.items():
        if value is not None:
            setattr(row, key, value)
    ctx.db.flush()
    old, new = changes(before, {k: getattr(row, k) for k in SETTINGS})
    if new:
        ctx.record(
            Event("organization.updated", "success", "organization", row.id, old=old, new=new)
        )
    return row


def save_logo(ctx: Context, data: bytes) -> Organization:
    """Scan, then redraw the picture so that nothing but its pixels is kept."""
    access.require(ctx.grants, "organization.update", access.ORGANIZATION)
    if len(data) > MAX_LOGO_BYTES:
        raise invalid("file", "too_large")
    malware.scan(data)
    try:
        with Image.open(io.BytesIO(data), formats=("PNG", "JPEG", "WEBP")) as image:
            if image.width * image.height > MAX_LOGO_PIXELS:
                raise invalid("file", "too_large")
            picture = image.convert("RGBA")
    except UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError:
        raise invalid("file", "not_an_image") from None
    picture.thumbnail((512, 512))
    output = io.BytesIO()
    picture.save(output, "WEBP", quality=90)
    row = organization(ctx)
    row.logo_file_key = storage.save(row.id, "logo", "webp", output.getvalue())
    ctx.db.flush()
    ctx.record(Event("organization.logo_updated", "success", "organization", row.id))
    return row


def _school_scopes(ctx: Context, code: str) -> tuple[bool, set[UUID | None], set[UUID | None]]:
    scopes = ctx.grants.scopes(code)
    return (
        access.ORGANIZATION in scopes,
        {s.school_id for s in scopes if s.type == "school"},
        {s.campus_id for s in scopes if s.type == "campus"},
    )


def schools(ctx: Context) -> list[tuple[School, list[Campus]]]:
    """Schools in scope. A campus-only user sees their school with just their campuses."""
    everything, school_ids, campus_ids = _school_scopes(ctx, "school.view")
    result: list[tuple[School, list[Campus]]] = []
    campuses = list(ctx.db.scalars(select(Campus).order_by(Campus.created_at, Campus.id)))
    for school in ctx.db.scalars(select(School).order_by(School.name)):
        whole = everything or school.id in school_ids
        shown = [c for c in campuses if c.school_id == school.id and (whole or c.id in campus_ids)]
        if whole or shown:
            result.append((school, shown))
    return result


def visible_school(ctx: Context, school_id: UUID) -> tuple[School, list[Campus]]:
    for school, campuses in schools(ctx):
        if school.id == school_id:
            return school, campuses
    raise not_found()


def add_school(ctx: Context, name: str, campus_name: str, location: str | None) -> School:
    access.require(ctx.grants, "school.manage", access.ORGANIZATION)
    school = School(id=uuid7(), organization_id=ctx.organization.id, name=name)
    ctx.db.add(school)
    ctx.db.flush()
    ctx.record(
        Event("school.created", "success", "school", school.id, school.id, new={"name": name})
    )
    _add_campus(ctx, school.id, campus_name, location)
    return school


def _add_campus(ctx: Context, school_id: UUID, name: str, location: str | None) -> Campus:
    campus = Campus(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=school_id,
        name=name,
        location=location,
    )
    ctx.db.add(campus)
    ctx.db.flush()
    new = {"name": name, "location": location}
    ctx.record(
        Event("campus.created", "success", "campus", campus.id, school_id, campus.id, new=new)
    )
    return campus


def update_school(ctx: Context, school_id: UUID, values: dict[str, Any]) -> School:
    school, _ = visible_school(ctx, school_id)
    access.require(ctx.grants, "school.manage", access.school(school_id))
    if school.status == "suspended":
        raise conflict("school_suspended")
    _apply(ctx, "school.updated", school, ("name", "status"), values, school_id, None)
    return school


def add_campus(ctx: Context, school_id: UUID, name: str, location: str | None) -> Campus:
    school, _ = visible_school(ctx, school_id)
    access.require(ctx.grants, "campus.manage", access.school(school_id))
    if school.status != "active":
        raise conflict("school_suspended" if school.status == "suspended" else "status_conflict")
    return _add_campus(ctx, school_id, name, location)


def update_campus(ctx: Context, campus_id: UUID, values: dict[str, Any]) -> Campus:
    found = [c for _, campuses in schools(ctx) for c in campuses if c.id == campus_id]
    if not found:
        raise not_found()
    campus = found[0]
    access.require(ctx.grants, "campus.manage", access.campus(campus.school_id, campus_id))
    # The lock stops two people deactivating the last two campuses at the same moment.
    school = ctx.db.scalars(
        select(School).where(School.id == campus.school_id).with_for_update()
    ).one()
    if school.status == "suspended":
        raise conflict("school_suspended")
    if values.get("status") == "inactive" and campus.status == "active":
        others = ctx.db.execute(
            select(func.count())
            .select_from(Campus)
            .where(Campus.school_id == school.id, Campus.status == "active", Campus.id != campus_id)
        ).scalar_one()
        if school.status == "active" and others == 0:
            raise conflict("last_active_campus")
    fields = ("name", "location", "status")
    _apply(ctx, "campus.updated", campus, fields, values, school.id, campus_id)
    return campus


def _apply(
    ctx: Context,
    action: str,
    row: School | Campus,
    fields: tuple[str, ...],
    values: dict[str, Any],
    school_id: UUID,
    campus_id: UUID | None,
) -> None:
    before = {k: getattr(row, k) for k in fields}
    for key, value in values.items():
        if value is not None or key == "location":
            setattr(row, key, value)
    ctx.db.flush()
    old, new = changes(before, {k: getattr(row, k) for k in fields})
    if new:
        kind = action.split(".")[0]
        ctx.record(Event(action, "success", kind, row.id, school_id, campus_id, old=old, new=new))
