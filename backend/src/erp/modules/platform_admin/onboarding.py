"""Creating a customer as one operation (FR-002 to FR-004).

Everything happens in one transaction on the platform connection, through each module's interface.
If any step fails, nothing is saved and the request can be repeated.
"""

from dataclasses import dataclass
from uuid import UUID, uuid7

from erp.core.errors import conflict, invalid
from erp.core.request_context import Context
from erp.core.tenancy import organization_context
from erp.modules.access import public as access
from erp.modules.audit.public import Event, record
from erp.modules.identity import public as identity
from erp.modules.organizations import public as organizations

RESERVED = frozenset(
    "admin administrator api app assets auth billing blog cdn dashboard dev docs email ftp help"
    " internal login mail media ns1 ns2 platform portal root security smtp staff staging static"
    " status support system test webmail www".split()
)


@dataclass(frozen=True)
class NewCustomer:
    name: str
    slug: str
    school_name: str
    campus_name: str
    language: str
    time_zone: str
    admin_name: str
    admin_username: str
    admin_email: str


def onboard(ctx: Context, new: NewCustomer) -> UUID:
    if new.slug in RESERVED:
        raise invalid("slug", "reserved")
    if "--" in new.slug:  # avoids lookalikes built from internationalized domain names
        raise invalid("slug", "invalid")
    db = ctx.platform
    organization_id = uuid7()
    with organization_context(db, organization_id):
        organizations.create_customer(
            db, organization_id, new.slug, new.name, new.language, new.time_zone
        )
        organizations.create_first_school(db, new.school_name, new.campus_name)
        access.create_standard_roles(db)
        user_id = identity.create_user(db, new.admin_name, new.admin_username, new.admin_email)
        role = access.role_by_key(db, access.ORGANIZATION_ADMINISTRATOR)
        assigned = access.assign(db, user_id, role, access.ORGANIZATION, None)
        identity.request_invitation(db, user_id)
        created = Event(
            "organization.created",
            "success",
            "organization",
            organization_id,
            new={"name": new.name, "slug": new.slug},
        )
        record(db, ctx.actor, created)
        record(
            db, ctx.actor, access.assignment_event("assignment.created", assigned, new.admin_name)
        )
        invited = Event("invitation.requested", "success", "user", user_id, person=new.admin_name)
        record(db, ctx.actor, invited)
    record(db, ctx.actor, created)
    return organization_id


def resend_invitation(ctx: Context, organization_id: UUID) -> None:
    """Send a new invitation to administrators who have not activated their account yet."""
    db = ctx.platform
    organizations.get_customer(db, organization_id)
    with organization_context(db, organization_id):
        people = identity.get_users(db, access.administrators(db))
        waiting = [u for u in people.values() if u.status == "invited" and u.email]
        if not waiting:
            raise conflict("status_conflict")
        for user in waiting:
            # The worker revokes the earlier link when it creates the new one.
            identity.request_invitation(db, user.id)
            invited = Event(
                "invitation.requested", "success", "user", user.id, person=user.full_name
            )
            record(db, ctx.actor, invited)
