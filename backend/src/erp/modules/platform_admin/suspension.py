"""Stopping and restoring access without changing any data (FR-006)."""

from uuid import UUID

from erp.core.errors import conflict, not_found
from erp.core.request_context import Context
from erp.core.tenancy import organization_context
from erp.modules.access import public as access
from erp.modules.audit.public import Event, record
from erp.modules.identity import public as identity
from erp.modules.organizations import public as organizations


def _record_both(ctx: Context, organization_id: UUID, event: Event) -> None:
    """In the customer's history and in the platform's."""
    with organization_context(ctx.platform, organization_id):
        record(ctx.platform, ctx.actor, event)
    record(ctx.platform, ctx.actor, event)


def set_organization_status(ctx: Context, organization_id: UUID, status: str, reason: str) -> None:
    old = organizations.set_customer_status(ctx.platform, organization_id, status, reason)
    if status == "suspended":
        with organization_context(ctx.platform, organization_id):
            identity.end_sessions(ctx.platform, "organization_suspended")
    action = "organization.suspended" if status == "suspended" else "organization.reactivated"
    _record_both(
        ctx,
        organization_id,
        Event(
            action,
            "success",
            "organization",
            organization_id,
            old={"status": old},
            new={"status": status, "reason": reason},
        ),
    )


def set_school_status(
    ctx: Context, organization_id: UUID, school_id: UUID, suspended: bool, reason: str
) -> None:
    organizations.get_customer(ctx.platform, organization_id)
    with organization_context(ctx.platform, organization_id):
        old = organizations.set_school_suspension(ctx.platform, school_id, suspended, reason)
    _record_both(
        ctx,
        organization_id,
        Event(
            "school.suspended" if suspended else "school.reactivated",
            "success",
            "school",
            school_id,
            school_id,
            old={"status": old},
            new={"status": "suspended" if suspended else "active", "reason": reason},
        ),
    )


def reset_sole_administrator_mfa(
    ctx: Context, organization_id: UUID, user_id: UUID, reason: str
) -> None:
    organizations.get_customer(ctx.platform, organization_id)
    with organization_context(ctx.platform, organization_id):
        active = identity.active_ids(ctx.platform, access.administrators(ctx.platform))
        if user_id not in active:
            raise not_found()
        if len(active) > 1:
            raise conflict("other_administrators_exist")
        identity.remove_mfa(ctx.platform, user_id)
        person = identity.get_users(ctx.platform, [user_id])[user_id].full_name
    event = Event(
        "mfa.admin_reset", "success", "user", user_id, new={"reason": reason}, person=person
    )
    _record_both(ctx, organization_id, event)
