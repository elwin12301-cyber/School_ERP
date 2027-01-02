"""Settings, phone accounts and the office's changes to a guardian's preferences (story 5)."""

from typing import Any
from uuid import UUID

from sqlalchemy import select

from erp.adapters.messaging import base, providers
from erp.core import clock
from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.audit.public import Event
from erp.modules.communication import delivery, news, reach
from erp.modules.communication import schemas as s
from erp.modules.communication.models import PHONE_WAYS, Account, Settings
from erp.modules.identity import public as identity
from erp.modules.students import public as students


def _record(ctx: Context, school_id: UUID, action: str, **values: Any) -> None:
    ctx.record(
        Event(action, target_type="school", target_id=school_id, school_id=school_id, new=values)
    )


def get(ctx: Context, school_id: UUID) -> Settings:
    reach.setup(ctx, school_id)
    return reach.settings(ctx, school_id)


def save(ctx: Context, school_id: UUID, body: s.MessagingSave) -> Settings:
    reach.setup(ctx, school_id, change=True)
    row = reach.settings(ctx, school_id)
    if row.version != body.version:
        raise conflict("changed")
    new = body.model_dump(exclude_unset=True, exclude={"version"})
    for key, value in new.items():
        # A null clears a time, and means "not sent" for a switch.
        if value is not None or key.startswith("quiet_"):
            setattr(row, key, value)
    if bool(row.quiet_from) != bool(row.quiet_to):
        raise invalid("quiet_to", "required")
    if row.version:
        row.version += 1
    else:
        row.version = 1
        ctx.db.add(row)
    ctx.db.flush()
    _record(ctx, school_id, "comm_settings.updated", **new)
    return row


def _account(ctx: Context, school_id: UUID, way: str) -> Account | None:
    query = select(Account).where(Account.school_id == school_id, Account.way == way)
    return ctx.db.scalars(query).one_or_none()


def _shown(ctx: Context, school_id: UUID, way: str, row: Account | None) -> dict[str, Any]:
    return {
        "way": way,
        "provider": row.provider if row else None,
        "key_id": row.key_id if row else None,
        "monthly_limit": row.monthly_limit if row else None,
        "sent_this_month": delivery.sent_this_month(ctx.db, school_id, way),
        "tested": bool(row and row.tested_at),
        "on": bool(row and row.on),
        "version": row.version if row else 0,
    }


def ways(ctx: Context, school_id: UUID) -> dict[str, Any]:
    reach.setup(ctx, school_id)
    reach.enabled(ctx, school_id)
    return {
        "items": [_shown(ctx, school_id, w, _account(ctx, school_id, w)) for w in PHONE_WAYS],
        "providers": sorted(providers.available()),
    }


def _phone_way(way: str) -> None:
    if way not in PHONE_WAYS:
        raise not_found()


def save_way(ctx: Context, school_id: UUID, way: str, body: s.WaySave) -> dict[str, Any]:
    reach.setup(ctx, school_id, change=True)
    reach.enabled(ctx, school_id)
    _phone_way(way)
    ctx.require_confirmation()
    if body.provider not in providers.available():
        raise invalid("provider", "unknown")
    row = _account(ctx, school_id, way)
    if (row.version if row else 0) != body.version:
        raise conflict("changed")
    secret = identity.cipher().encrypt(body.secret.encode()) if body.secret else None
    if row is None:
        if secret is None:
            raise invalid("secret", "required")
        row = Account(
            organization_id=ctx.organization.id,
            school_id=school_id,
            way=way,
            provider=body.provider,
            key_id=body.key_id,
            secret=secret,
            monthly_limit=body.monthly_limit,
            on=False,
            version=1,
        )
        ctx.db.add(row)
    else:
        # A changed account must be tested again.
        if secret or (row.provider, row.key_id) != (body.provider, body.key_id):
            row.tested_at = None
        row.provider, row.key_id = body.provider, body.key_id
        row.secret = secret or row.secret
        row.monthly_limit = body.monthly_limit
        row.version += 1
    if body.on and row.tested_at is None:
        raise conflict("way_not_set_up")
    row.on = body.on
    ctx.db.flush()
    _record(
        ctx,
        school_id,
        "comm_way.saved",
        way=way,
        provider=body.provider,
        monthly_limit=body.monthly_limit,
        on=body.on,
    )
    return _shown(ctx, school_id, way, row)


def test_way(ctx: Context, school_id: UUID, way: str, phone: str) -> dict[str, Any]:
    reach.setup(ctx, school_id, change=True)
    reach.enabled(ctx, school_id)
    _phone_way(way)
    row = _account(ctx, school_id, way)
    provider = providers.available().get(row.provider) if row else None
    number = students.phone(phone)
    if row is None or provider is None:
        raise conflict("way_not_set_up")
    if number is None:
        raise invalid("phone", "invalid")
    account = base.Account(row.key_id, identity.cipher().decrypt(row.secret).decode())
    try:
        provider.send(account, way, number, "Test message")
    except Exception:
        _record(ctx, school_id, "comm_way.tested", way=way, result="failed")
        row.tested_at, row.on = None, False
    else:
        _record(ctx, school_id, "comm_way.tested", way=way, result="sent")
        row.tested_at = clock.now()
    row.version += 1
    ctx.db.flush()
    return _shown(ctx, school_id, way, row)


def guardian_preference(ctx: Context, guardian_id: UUID, way: str, allowed: bool) -> dict[str, Any]:
    """For a guardian who asks the office. Only for a family of the office's own schools."""
    schools = [
        school
        for school in ctx.grants.hierarchy.school_names
        if ctx.grants.holds_in_school("message.setup", school)
    ]
    found = any(
        students.family_contacts(ctx, school, academics.today(ctx), guardian_ids=[guardian_id])
        for school in schools
    )
    if not found:
        raise not_found()
    news.set_preference(ctx, way, allowed, guardian=guardian_id, user=None)
    return news.shown(ctx, {guardian_id}, set())
