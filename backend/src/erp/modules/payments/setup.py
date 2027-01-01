"""The school's own account with a provider (Story 5, research R13 and R14)."""

from datetime import timedelta
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import func, select

from erp.adapters import payments as providers
from erp.adapters.payments.base import Keys, ProviderRefused, ProviderUnavailable
from erp.core import clock
from erp.core.errors import AppError, conflict
from erp.core.request_context import Context
from erp.core.settings import get_settings
from erp.modules.audit.public import Event, changes
from erp.modules.identity import public as identity
from erp.modules.payments import common, schedule
from erp.modules.payments import schemas as s
from erp.modules.payments.models import PaymentAccount, PaymentSettings, ProviderMessage

OLD_SECRET = timedelta(hours=24)  # repeated messages still use it
SMALLEST = 100  # paise. Providers take nothing below one rupee


def account_of(ctx: Context, school_id: UUID) -> PaymentAccount | None:
    query = select(PaymentAccount).where(
        PaymentAccount.school_id == school_id, PaymentAccount.status != "replaced"
    )
    return ctx.db.scalars(query).one_or_none()


def settings_of(ctx: Context, school_id: UUID) -> PaymentSettings:
    """Until the first change online payment is off, with version 0."""
    row = ctx.db.get(PaymentSettings, school_id)
    return row or PaymentSettings(
        school_id=school_id, organization_id=ctx.organization.id, online=False,
        part_payments=False, lowest_amount=None, version=0,
    )  # fmt: skip


def taking(ctx: Context, school_id: UUID) -> tuple[PaymentAccount, PaymentSettings] | None:
    """The account that receives money now, or None while the school takes no online payments."""
    account, row = account_of(ctx, school_id), settings_of(ctx, school_id)
    working = account is not None and account.status == "working"
    if not row.online or not working or school_id not in ctx.grants.hierarchy.active_schools:
        return None
    assert account is not None  # noqa: S101
    return account, row


def view(ctx: Context, school_id: UUID) -> Any:
    common.require(ctx, school_id)
    account, row = account_of(ctx, school_id), settings_of(ctx, school_id)
    address, newest = None, None
    if account:
        own = get_settings().organization_url(ctx.organization.slug)
        address = f"{own}/api/v1/provider-messages/{account.id}"
        newest = ctx.db.scalar(
            select(func.max(ProviderMessage.received_at)).where(
                ProviderMessage.account_id == account.id
            )
        )
    return {
        "school_id": school_id,
        "providers": providers.offered(),
        "provider": account.provider if account else None,
        "key_ending": account.key_id[-4:] if account else None,
        "test": account.test if account else None,
        "status": account.status if account else "none",
        "checked_at": account.checked_at if account else None,
        "message_address": address,
        "last_message_at": newest,
        "online": row.online,
        "part_payments": row.part_payments,
        "lowest_amount": row.lowest_amount,
        "version": row.version,
    }


def _locked(ctx: Context, school_id: UUID, version: int) -> PaymentSettings:
    """The settings, which also guard the account. One change at a time."""
    query = select(PaymentSettings).where(PaymentSettings.school_id == school_id).with_for_update()
    row = ctx.db.scalars(query).one_or_none() or settings_of(ctx, school_id)
    if row.version != version:
        raise conflict("changed")
    ctx.db.add(row)
    row.version = version + 1
    return row


def save_account(ctx: Context, school_id: UUID, body: s.PaymentAccountSave) -> Any:
    common.require(ctx, school_id, "payment.settings")
    common.require_open(ctx, school_id)
    ctx.require_confirmation()
    _locked(ctx, school_id, body.version)
    keys = Keys(body.key_id, body.key_secret)
    _check(ctx, school_id, body.provider, keys)
    hide = identity.cipher().encrypt
    old, now = account_of(ctx, school_id), clock.now()
    if old and (old.provider, old.key_id) == (body.provider, body.key_id):
        account = old  # the same address for messages
        account.version += 1
        if identity.cipher().decrypt(old.message_secret).decode() != body.message_secret:
            account.earlier_message_secret = old.message_secret
            account.earlier_until = now + OLD_SECRET
        account.key_secret = hide(body.key_secret.encode())
        account.message_secret = hide(body.message_secret.encode())
    else:
        if old:
            old.status = "replaced"
            old.version += 1
            ctx.db.flush()
        account = PaymentAccount(
            id=uuid7(),
            organization_id=ctx.organization.id,
            school_id=school_id,
            provider=body.provider,
            key_id=body.key_id,
            key_secret=hide(body.key_secret.encode()),
            message_secret=hide(body.message_secret.encode()),
            test=providers.by_name(body.provider).kind_of(keys) == "test",
        )
        ctx.db.add(account)
    account.status, account.checked_at = "working", now
    ctx.db.flush()
    schedule.settlements(ctx.db, account.id)
    values = {"provider": body.provider, "key_ending": body.key_id[-4:], "test": account.test}
    ctx.record(Event("payment_account.connected", school_id=school_id, new=values))
    return view(ctx, school_id)


def _check(ctx: Context, school_id: UUID, provider: str, keys: Keys) -> None:
    """With the provider, before anything is saved."""
    reason = None if providers.fits(provider, keys) else "wrong kind of keys"
    if reason is None:
        try:
            providers.by_name(provider).check(keys)
        except ProviderRefused:
            reason = "not accepted by the provider"
        except ProviderUnavailable:
            raise AppError(503, "provider_unavailable") from None
    if reason:
        values = {"provider": provider, "reason": reason}
        event = Event("payment_account.refused", "failed", school_id=school_id, new=values)
        raise AppError(409, "account_refused", event=event)


def save_settings(ctx: Context, school_id: UUID, body: s.PaymentSettingsSave) -> Any:
    common.require(ctx, school_id, "payment.settings")
    common.require_open(ctx, school_id)
    if body.online:
        ctx.require_confirmation()
    row = _locked(ctx, school_id, body.version)
    names = ("online", "part_payments", "lowest_amount")
    before = {n: getattr(row, n) for n in names}
    for name in names:
        value = getattr(body, name)
        if name in body.model_fields_set and (value is not None or name == "lowest_amount"):
            setattr(row, name, value)
    account = account_of(ctx, school_id)
    if row.online and not before["online"] and (account is None or account.status != "working"):
        raise conflict("account_refused")
    ctx.db.flush()
    old, new = changes(before, {n: getattr(row, n) for n in names})
    if new:
        event = Event("payment_settings.updated", school_id=school_id, old=old, new=new)
        ctx.record(event)
    return view(ctx, school_id)
