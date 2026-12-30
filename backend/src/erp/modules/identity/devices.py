"""Recognizes devices by a random cookie, to send new-device notices."""

from uuid import UUID, uuid7

from sqlalchemy import select

from erp.core import clock
from erp.core.request_context import Context
from erp.modules.identity import mail
from erp.modules.identity.models import KnownDevice
from erp.modules.identity.sessions import device_label
from erp.modules.identity.tokens import hash_token, new_token

COOKIE = "device"
YEAR = 365 * 24 * 3600


def remember(ctx: Context, user_id: UUID) -> None:
    value = ctx.request.cookies.get(COOKIE) or new_token()
    hashed = hash_token(value)
    now = clock.now()
    known = {
        d.device_hash: d
        for d in ctx.db.scalars(select(KnownDevice).where(KnownDevice.user_id == user_id))
    }
    if hashed in known:
        known[hashed].last_seen_at = now
    else:
        if known:  # the first device is the one used to activate the account
            mail.notify(ctx.db, user_id, "new_device", device_label(ctx.user_agent))
        ctx.db.add(
            KnownDevice(
                id=uuid7(),
                organization_id=ctx.organization.id,
                user_id=user_id,
                device_hash=hashed,
                first_seen_at=now,
                last_seen_at=now,
            )
        )
        ctx.db.flush()
    ctx.cookies[COOKIE] = (value, YEAR)
