"""What leaves the system (research R4 to R6). Every message outside the portal goes through here.

Each delivery is one background job. It is marked as being sent, and that is saved, before the
provider is asked. One found that way again is left as unknown, so nothing is sent twice.
"""

import smtplib
from collections.abc import Callable
from datetime import UTC, datetime, time, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from erp.adapters import email
from erp.adapters.messaging import base, providers
from erp.core import clock, jobs
from erp.core.errors import messages
from erp.core.request_context import Context, unattended_context
from erp.core.settings import get_settings
from erp.core.tenancy import current_organization, tenant_transaction
from erp.modules.audit.public import Event
from erp.modules.communication import audience, reach
from erp.modules.communication.models import (
    PHONE_WAYS,
    Account,
    Circular,
    CircularText,
    Delivery,
    Preference,
    Recipient,
)
from erp.modules.identity import public as identity

TRIES = 3
# Alerts are given the earliest time, so that they are taken before everything waiting (R5).
FIRST = datetime(2000, 1, 1, tzinfo=UTC)
MAY_HAVE_GONE = ("sending", "sent", "delivered", "unknown")
NOT_TAKEN = (
    smtplib.SMTPRecipientsRefused,
    smtplib.SMTPSenderRefused,
    smtplib.SMTPDataError,
    smtplib.SMTPConnectError,
    ConnectionRefusedError,
    base.Refused,
)

Automatic = Callable[[Context, Circular], list[audience.Person] | None]
# Filled by `automatic.py`: who to tell now, or None if it is no longer so.
automatic_people: list[Automatic] = []


def _urgent(row: Circular) -> bool:
    """Goes at once, whatever the quiet hours: an alert, or a child who did not get on the bus."""
    return row.kind == "alert" or row.event == "missed_bus"


def release(db: Session, row: Circular) -> None:
    row.status = "sending"
    after = FIRST if _urgent(row) else row.send_at
    jobs.enqueue(db, "comm_send", {"circular_id": str(row.id)}, f"comm:{row.id}", after)


def quiet_until(quiet_from: str | None, quiet_to: str | None, zone: str) -> datetime | None:
    """The end of the quiet hours, if it is quiet now."""
    if not quiet_from or not quiet_to or quiet_from == quiet_to:
        return None
    now = clock.now().astimezone(ZoneInfo(zone))
    start, end = time.fromisoformat(quiet_from), time.fromisoformat(quiet_to)
    at = now.time()
    quiet = start <= at < end if start < end else at >= start or at < end
    if not quiet:
        return None
    ends = datetime.combine(now.date(), end, now.tzinfo)
    return ends if ends > now else ends + timedelta(days=1)


def phone_accounts(db: Session, school_id: UUID) -> dict[str, Account]:
    query = select(Account).where(
        Account.school_id == school_id, Account.on, Account.tested_at.is_not(None)
    )
    return {a.way: a for a in db.scalars(query)}


def preferences(
    db: Session, guardians: set[UUID], users: set[UUID]
) -> dict[tuple[UUID, str], bool]:
    """What each person said about each way. Keys are the guardian or the account, and the way."""
    query = select(Preference).where(
        Preference.guardian_id.in_(guardians) | Preference.user_id.in_(users)
    )
    return {(p.guardian_id or p.user_id, p.way): p.allowed for p in db.scalars(query)}  # type: ignore[misc]


def _deliveries(ctx: Context, row: Circular, people: list[audience.Person]) -> None:
    settings = reach.settings(ctx, row.school_id)
    ways = (["email"] if settings.email_on else []) + sorted(phone_accounts(ctx.db, row.school_id))
    said = preferences(
        ctx.db,
        {p.guardian_id for p in people if p.guardian_id},
        {p.user_id for p in people if p.user_id},
    )
    urgent = _urgent(row)
    after = (
        FIRST
        if urgent
        else quiet_until(settings.quiet_from, settings.quiet_to, ctx.organization.time_zone)
    )
    for person in people:
        recipient = Recipient(
            organization_id=ctx.organization.id,
            circular_id=row.id,
            guardian_id=person.guardian_id,
            user_id=person.user_id,
            application_id=person.application_id,
            student_ids=[str(i) for i in person.student_ids],
            portal=person.portal,
        )
        ctx.db.add(recipient)
        ctx.db.flush()
        who = person.guardian_id or person.user_id
        for way in ways:
            phone = way in PHONE_WAYS
            reason = None
            if not (person.phone if phone else person.email):
                reason = "no_address"
            elif phone and not said.get((who, way), False):  # type: ignore[arg-type]
                reason = "not_agreed"
            elif not phone and not urgent and said.get((who, way)) is False:  # type: ignore[arg-type]
                reason = "stopped"
            delivery = Delivery(
                organization_id=ctx.organization.id,
                recipient_id=recipient.id,
                way=way,
                status="not_possible" if reason else "waiting",
                reason=reason,
                at=clock.now(),
            )
            ctx.db.add(delivery)
            ctx.db.flush()
            if not reason:
                _queue(ctx.db, delivery.id, 0, after)


def _queue(db: Session, delivery_id: UUID, tries: int, after: datetime | None) -> None:
    payload = {"delivery_id": str(delivery_id)}
    jobs.enqueue(db, "comm_deliver", payload, f"deliver:{delivery_id}:{tries}", after)


@jobs.handler("comm_send")
def send(db: Session, payload: dict[str, Any]) -> None:
    """Fix who is told, and queue each delivery (FR-003)."""
    query = select(Circular).where(Circular.id == UUID(payload["circular_id"])).with_for_update()
    row = db.scalars(query).one_or_none()
    if row is None or row.status != "sending":
        return
    ctx = unattended_context(db, "comm.send", "Messaging")
    people: list[audience.Person] | None
    if row.kind == "automatic":
        people = automatic_people[0](ctx, row)
        if people is None:
            row.status, row.reason = "withdrawn", "no_longer_so"
            return
    else:
        aim = audience.target(ctx, row.school_id, row.audience, strict=False)
        people = audience.people(ctx, row.school_id, aim)
    _deliveries(ctx, row, people)
    row.status, row.sent_at = "sent", clock.now()
    ctx.record(
        Event(
            "comm_circular.sent",
            target_type="circular",
            target_id=row.id,
            school_id=row.school_id,
            campus_id=row.campus_id,
            new={"kind": row.kind, "status": "sent", "people": len(people)},
        )
    )


def sent_this_month(db: Session, school_id: UUID, way: str) -> int:
    now = clock.now()
    query = (
        select(func.count())
        .select_from(Delivery)
        .join(Recipient, Recipient.id == Delivery.recipient_id)
        .join(Circular, Circular.id == Recipient.circular_id)
        .where(
            Circular.school_id == school_id,
            Delivery.way == way,
            Delivery.status.in_(MAY_HAVE_GONE),
            Delivery.at >= datetime(now.year, now.month, 1, tzinfo=UTC),
        )
    )
    return db.execute(query).scalar_one()


def pick(texts: list[CircularText], *languages: str | None) -> CircularText:
    """The reader's language if the writer used it (FR-006)."""
    found = {t.language: t for t in texts}
    return next((found[x] for x in languages if x in found), texts[0])


def _prepare(db: Session, delivery: Delivery) -> Callable[[], None] | None:
    """The call that sends this delivery, or None after noting why there is none."""
    recipient = db.get_one(Recipient, delivery.recipient_id)
    row = db.get_one(Circular, recipient.circular_id)
    if row.status == "withdrawn":
        delivery.status, delivery.reason = "not_possible", "withdrawn"
        return None
    ctx = unattended_context(db, "comm.deliver", "Messaging")
    phone, address, language = _addresses(ctx, row, recipient)
    wanted = phone if delivery.way in PHONE_WAYS else address
    if not wanted:
        delivery.status, delivery.reason = "not_possible", "no_address"
        return None
    language = language or ctx.organization.default_language
    slug = ctx.organization.slug
    school = ctx.grants.hierarchy.school_names.get(row.school_id, ctx.organization.name)
    spoken = None
    if row.kind != "automatic":
        query = select(CircularText).where(CircularText.circular_id == row.id)
        spoken = pick(list(db.scalars(query)), language, ctx.organization.default_language)
    if delivery.way in PHONE_WAYS:
        account = phone_accounts(db, row.school_id).get(delivery.way)
        provider = providers.available().get(account.provider) if account else None
        if account is None or provider is None:
            delivery.status, delivery.reason = "not_possible", "not_set_up"
            return None
        if sent_this_month(db, row.school_id, delivery.way) >= account.monthly_limit:
            delivery.status, delivery.reason = "failed", "limit"
            return None
        if spoken:
            words = f"{school}: {spoken.title}. {spoken.body}"
        else:
            words = messages(language, "emails")["phone.news"].format(
                school=school, address=get_settings().organization_url(slug)
            )
        key = base.Account(account.key_id, identity.cipher().decrypt(account.secret).decode())
        way = delivery.way
        return lambda: provider.send(key, way, wanted, words)
    if spoken is None:
        return lambda: email.send(wanted, "school_news", language, slug, school=school)
    body = spoken.body
    if row.file_key:
        body += "\n\n" + messages(language, "emails")["written.file"]
    title = spoken.title
    return lambda: email.send(wanted, "written", language, slug, subject=title, body=body)


def _addresses(
    ctx: Context, row: Circular, recipient: Recipient
) -> tuple[str | None, str | None, str | None]:
    """Phone, email and language, looked up when sending. Addresses are never copied."""
    if recipient.user_id:
        user = identity.get_users(ctx.db, [recipient.user_id]).get(recipient.user_id)
        if user is None or user.status != "active":
            return None, None, None
        return None, user.email if user.email_verified else None, user.language
    if recipient.guardian_id:
        aim = audience.Target(student_ids=[UUID(i) for i in recipient.student_ids])
        people = audience.people(ctx, row.school_id, aim)
        found = next((p for p in people if p.guardian_id == recipient.guardian_id), None)
        return (found.phone, found.email, found.language) if found else (None, None, None)
    people = automatic_people[0](ctx, row) or []
    found = next((p for p in people if p.application_id == recipient.application_id), None)
    return (found.phone, found.email, found.language) if found else (None, None, None)


@jobs.handler("comm_deliver")
def deliver(db: Session, payload: dict[str, Any]) -> None:
    organization_id = current_organization(db)
    delivery_id = UUID(payload["delivery_id"])
    with tenant_transaction(organization_id) as own:
        delivery = own.get(Delivery, delivery_id, with_for_update=True)
        if delivery is None or delivery.status not in ("waiting", "sending"):
            return
        if delivery.status == "sending":  # a worker stopped in the middle
            delivery.status = "unknown"
            return
        call = _prepare(own, delivery)
        if call is None:
            return
        delivery.status, delivery.at = "sending", clock.now()
    status, reason = "sent", None
    try:
        call()
    except NOT_TAKEN:
        status, reason = "waiting", "refused"
    except Exception:
        status, reason = "unknown", "no_answer"
    with tenant_transaction(organization_id) as own:
        delivery = own.get_one(Delivery, delivery_id)
        if status == "waiting":
            delivery.tries += 1
            if delivery.tries >= TRIES:
                status = "failed"
            else:
                later = clock.now() + timedelta(minutes=delivery.tries)
                _queue(own, delivery.id, delivery.tries, later)
        delivery.status, delivery.reason, delivery.at = status, reason, clock.now()
