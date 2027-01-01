"""Work in the background (research R7, R10). Also done while an organization is suspended."""

import logging
from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from erp.adapters.payments.base import KeysRefused, ProviderRefused, ProviderUnavailable
from erp.core import clock, jobs
from erp.core.request_context import Context, unattended_context
from erp.modules.fees import public as fees
from erp.modules.payments import confirming, refunds, schedule, settlements
from erp.modules.payments.models import (
    OnlineRefund,
    PaymentAccount,
    PaymentAttempt,
    ProviderMessage,
)

log = logging.getLogger("erp.payments")
UNTRIED = timedelta(minutes=55)  # nobody is still on the provider's page
MESSAGE_ENDS = timedelta(days=7)

fees.register(refunds.Refunds())


def _context(db: Session, operation: str) -> Context:
    return unattended_context(db, operation, fees.PROVIDER)


@jobs.handler("check_payment")
def check_payment(db: Session, payload: dict[str, Any]) -> None:
    ctx = _context(db, "check_payment")
    attempt = db.get_one(PaymentAttempt, UUID(payload["attempt_id"]))
    if attempt.status in ("confirmed", "expired"):
        return
    progress = None
    try:
        progress = confirming.check(ctx, attempt)
    except (ProviderRefused, ProviderUnavailable) as error:
        log.warning("payment not checked: %s", type(error).__name__)
    if attempt.status == "confirmed" or not payload["planned"]:
        return
    now = clock.now()
    attempt.checks += 1
    if now >= attempt.expires_at and progress is not None:
        attempt.next_check_at = None
        if attempt.status == "started":
            attempt.status, attempt.tried = "expired", False
        return
    if progress == "untried" and now - attempt.started_at > UNTRIED:
        confirming.fail(ctx, attempt)  # asked for again all the same
    attempt.next_check_at = schedule.following(attempt.started_at)
    schedule.payment(db, attempt.id, attempt.next_check_at)


@jobs.given_up("check_payment")
def check_payment_later(db: Session, payload: dict[str, Any]) -> None:
    if payload["planned"]:
        schedule.payment(db, UUID(payload["attempt_id"]), clock.now() + schedule.LATER)


@jobs.handler("check_refund")
def check_refund(db: Session, payload: dict[str, Any]) -> None:
    ctx = _context(db, "check_refund")
    row = db.get_one(OnlineRefund, UUID(payload["refund_id"]))
    if row.status not in ("sending", "sent"):
        return
    try:
        refunds.ask(ctx, row)
    except (KeysRefused, ProviderUnavailable) as error:
        # Not an answer about the refund. Nobody may believe that the money did not go.
        log.warning("refund not checked: %s", type(error).__name__)
    except ProviderRefused:
        if row.status == "sending":
            refunds.refuse(ctx, row)
    if row.status not in ("sending", "sent") or not payload["planned"]:
        return
    row.checks += 1
    after = schedule.following(row.created_at, schedule.REFUND_CHECKS)
    if row.status == "sending" or after < row.created_at + schedule.REFUND_ENDS:
        schedule.refund(db, row.id, after)


@jobs.given_up("check_refund")
def check_refund_later(db: Session, payload: dict[str, Any]) -> None:
    if payload["planned"]:
        schedule.refund(db, UUID(payload["refund_id"]), clock.now() + schedule.LATER)


@jobs.handler("provider_message")
def provider_message(db: Session, payload: dict[str, Any]) -> None:
    """Says only where to look. If the provider does not answer, the job is tried again."""
    ctx = _context(db, "provider_message")
    message = db.get_one(ProviderMessage, UUID(payload["message_id"]))
    account = db.get_one(PaymentAccount, message.account_id)
    try:
        if "dispute" in message.kind:
            if message.number:
                refunds.dispute(ctx, account, message.number)
        elif message.kind.startswith("refund"):
            found = select(OnlineRefund).where(OnlineRefund.provider_refund_id == message.number)
            if row := db.scalars(found).one_or_none():
                refunds.ask(ctx, row)
        elif message.order_id:
            same = select(PaymentAttempt).where(
                PaymentAttempt.account_id == account.id,
                PaymentAttempt.order_id == message.order_id,
            )
            if attempt := db.scalars(same).one_or_none():
                confirming.check(ctx, attempt)
    except ProviderRefused as error:
        if isinstance(error, KeysRefused):
            raise
        log.warning("message about something unknown")
    message.done_at = clock.now()


@jobs.given_up("provider_message")
def provider_message_later(db: Session, payload: dict[str, Any]) -> None:
    """Nothing else tells us about a chargeback, so it is not given up within a week."""
    message = db.get_one(ProviderMessage, UUID(payload["message_id"]))
    if clock.now() < message.received_at + MESSAGE_ENDS:
        schedule.message(db, message.id, clock.now() + schedule.LATER)


@jobs.handler("read_settlements")
def read_settlements(db: Session, payload: dict[str, Any]) -> None:
    account = db.get_one(PaymentAccount, UUID(payload["account_id"]))
    if account.status == "replaced" and _idle(db, account):
        return
    schedule.settlements(db, account.id)
    settlements.read(_context(db, "read_settlements"), account)


@jobs.given_up("read_settlements")
def read_settlements_later(db: Session, payload: dict[str, Any]) -> None:
    schedule.settlements(db, UUID(payload["account_id"]))


def _idle(db: Session, account: PaymentAccount) -> bool:
    """A replaced account is read until its last payments have surely been transferred."""
    newest = select(PaymentAttempt.id).where(
        PaymentAttempt.account_id == account.id,
        PaymentAttempt.started_at > clock.now() - settlements.OLDEST,
    )
    return db.scalar(newest.limit(1)) is None
