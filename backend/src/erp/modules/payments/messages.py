"""What arrives without a person (research R12). Nothing in it is believed."""

from uuid import UUID, uuid7

from fastapi import Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from erp.core import clock
from erp.core.errors import AppError, not_found
from erp.core.request_context import Context
from erp.modules.audit.public import Event
from erp.modules.identity import public as identity
from erp.modules.payments import attempts, common, schedule
from erp.modules.payments.models import PaymentAccount, PaymentAttempt, ProviderMessage


def receive(ctx: Context, account_id: UUID, request: Request, body: bytes) -> Response:
    """Stored and answered at once. The work is done afterwards, so the provider never waits."""
    account = ctx.db.get(PaymentAccount, account_id)
    if account is None:
        raise not_found()
    secrets = [account.message_secret]
    if account.earlier_message_secret and account.earlier_until > clock.now():  # type: ignore[operator]
        secrets.append(account.earlier_message_secret)
    provider = common.provider_of(account)
    for hidden in secrets:
        secret = identity.cipher().decrypt(hidden).decode()
        if notice := provider.prove(secret, body, request.headers):
            break
    else:
        values = {"reason": "wrong signature"}
        event = Event("payment_message.refused", "denied", school_id=account.school_id, new=values)
        raise AppError(400, "invalid", event=event)
    added = ctx.db.scalar(
        insert(ProviderMessage)
        .values(
            id=uuid7(),
            organization_id=ctx.organization.id,
            account_id=account.id,
            event_id=notice.event_id,
            kind=notice.kind,
            order_id=notice.order_id,
            number=notice.number,
            received_at=clock.now(),
        )
        .on_conflict_do_nothing()  # the same message again
        .returning(ProviderMessage.id)
    )
    if added:
        schedule.message(ctx.db, added)
    return Response(status_code=200)


def came_back(ctx: Context, attempt_id: UUID) -> Response:
    """The guardian returns from the provider's page. Their own page then asks for the state."""
    query = select(PaymentAttempt).where(PaymentAttempt.id == attempt_id)
    attempt = ctx.db.scalars(query).one_or_none()
    if attempt is None:
        return RedirectResponse("/", 303)
    return RedirectResponse(attempts.page_of(attempt), 303)
