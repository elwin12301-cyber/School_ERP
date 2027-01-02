"""Who may write, and who may read, in communication (contracts/permissions.md).

Whatever is outside a person's view, and everything of a school that has not turned the feature on,
looks as if it did not exist.
"""

from uuid import UUID

from sqlalchemy import select

from erp.core.errors import conflict, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.access import public as access
from erp.modules.communication.models import Circular, Settings


def settings(ctx: Context, school_id: UUID) -> Settings:
    """The school's settings. Until the first change they are the usual ones, with version 0."""
    query = select(Settings).where(Settings.school_id == school_id)
    return ctx.db.scalars(query).one_or_none() or Settings(
        school_id=school_id,
        organization_id=ctx.organization.id,
        enabled=False,
        email_on=True,
        quiet_from=None,
        quiet_to=None,
        version=0,
    )


def enabled(ctx: Context, school_id: UUID) -> Settings:
    found = settings(ctx, school_id)
    if not found.enabled:
        raise not_found()
    return found


def require_active_school(ctx: Context, school_id: UUID) -> None:
    if school_id not in ctx.grants.hierarchy.active_schools:
        raise conflict("school_suspended")


def _known(ctx: Context, school_id: UUID, *codes: str) -> None:
    known = school_id in ctx.grants.hierarchy.school_names
    if not known or not any(ctx.grants.holds_in_school(c, school_id) for c in codes):
        raise not_found()


def writer(ctx: Context, school_id: UUID) -> Settings:
    """Before any operation on circulars of a school."""
    _known(ctx, school_id, "circular.send", "circular.section")
    return enabled(ctx, school_id)


def setup(ctx: Context, school_id: UUID, *, change: bool = False) -> None:
    """For the settings themselves, which are reached before the feature is on."""
    _known(ctx, school_id, "message.setup")
    if change:
        access.require(ctx.grants, "message.setup", access.school(school_id))
        require_active_school(ctx, school_id)


def scope(school_id: UUID, campus_id: UUID | None) -> access.Scope:
    return access.campus(school_id, campus_id) if campus_id else access.school(school_id)


def sends(ctx: Context, school_id: UUID, campus_id: UUID | None) -> bool:
    return ctx.grants.allows("circular.send", scope(school_id, campus_id))


def own_sections(ctx: Context) -> set[UUID]:
    """Sections the signed-in person teaches today."""
    return {w.section_id for w in academics.own_work(ctx)}


def circular(ctx: Context, circular_id: UUID, *, lock: bool = False) -> Circular:
    """A circular the person wrote, or may send."""
    query = select(Circular).where(Circular.id == circular_id)
    if lock:
        query = query.with_for_update()
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    writer(ctx, row.school_id)
    if row.written_by != ctx.user.id and not sends(ctx, row.school_id, row.campus_id):
        raise not_found()
    return row
