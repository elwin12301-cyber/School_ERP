"""Letters that open an account, and their use (FR-002, FR-003, research R2).

The code is shown to the staff member who makes the letter, once. Only its hash is stored.
"""

from typing import Any
from uuid import UUID

from sqlalchemy import select

from erp.core.errors import conflict, not_found
from erp.core.request_context import Context
from erp.core.settings import get_settings
from erp.modules.audit.public import Event
from erp.modules.identity import guardians as guardian_accounts
from erp.modules.identity import public as identity
from erp.modules.portal import giving
from erp.modules.portal import schemas as s
from erp.modules.portal.models import PortalAccess
from erp.modules.students import public as students


def create(ctx: Context, body: s.LettersCreate) -> Any:
    ctx.require_confirmation()
    if body.school_id not in ctx.grants.hierarchy.school_names:
        raise not_found()
    found = giving.active_children(ctx, body.guardian_ids, body.school_id)
    if set(found) != set(body.guardian_ids):
        raise not_found()
    if body.school_id not in ctx.grants.hierarchy.active_schools:
        raise conflict("school_suspended")
    address = f"{get_settings().organization_url(ctx.organization.slug)}/letter"
    result = []
    for guardian_id in body.guardian_ids:
        row, guardian, children = found[guardian_id]
        if not guardian.phone:
            raise conflict("phone_missing", guardian=guardian.name)
        username, code, until = guardian_accounts.issue_letter(ctx, row.user_id, guardian.name)
        result.append(
            {
                "guardian_id": guardian_id,
                "guardian_name": guardian.name,
                "school_name": ctx.grants.hierarchy.school_names[body.school_id],
                "address": address,
                "username": username,
                "code": code,
                # Letters are carried home by children, so they tell as little as possible.
                "children": [x.name.split()[0] for x in children],
                "expires_at": until,
            }
        )
        new = {"guardian": guardian.name, "students": [x.name for x in children]}
        students.record(ctx, children[0], "portal_letter.created", new=new)
    return result


def _open(ctx: Context, body: s.LetterCheck) -> tuple[UUID, str]:
    """The account of a letter and the guardian's name, if the code and the digits fit."""
    user_id = guardian_accounts.letter_owner(ctx, body.code)
    query = select(PortalAccess).where(
        PortalAccess.user_id == user_id, PortalAccess.status == "active"
    )
    rows = ctx.db.scalars(query).all()
    linked = students.children_of(ctx, {(r.guardian_id, r.student_id) for r in rows})
    if not linked or not students.phone_ends(ctx, linked[0].guardian_id, body.phone_digits):
        error = guardian_accounts.wrong_digits(ctx, body.code)
        reason = {"reason": "digits" if linked else "no access"}
        ctx.record(Event("portal_letter.failed", "failed", "user", user_id, new=reason))
        raise error
    return user_id, linked[0].guardian_name


def check(ctx: Context, body: s.LetterCheck) -> Any:
    user_id, name = _open(ctx, body)
    user = identity.get_users(ctx.db, [user_id])[user_id]
    return {
        "guardian_name": name,
        "username": user.username,
        "has_password": user.status == "active",
    }


def use(ctx: Context, body: s.LetterUse) -> Any:
    _open(ctx, body)
    replaced = guardian_accounts.use_letter(ctx, body.code, body.password, body.username)
    ctx.record(
        Event("portal_letter.used", "success", "user", ctx.user.id, new={"replaced": replaced})
    )
    steps = ctx.steps
    return {"next": steps[0] if steps else None}
