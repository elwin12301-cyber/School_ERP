"""When background work happens. What it does is in `jobs`."""

from datetime import date, datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from erp.core import clock, jobs
from erp.modules.organizations import public as organizations

# After an attempt began, then every 6 hours until it ends (research R7).
CHECKS = tuple(timedelta(minutes=m) for m in (2, 5, 15, 60))
REFUND_CHECKS = tuple(timedelta(minutes=m) for m in (5, 60))
LATER = timedelta(hours=6)
REFUND_ENDS = timedelta(days=30)
NIGHT = time(2)


def following(started: datetime, table: tuple[timedelta, ...] = CHECKS) -> datetime:
    """The next time to ask."""
    now = clock.now()
    return next((started + d for d in table if started + d > now), now + LATER)


def payment(db: Session, attempt_id: UUID, after: datetime | None = None) -> None:
    """Ask at a planned time, or now because something happened."""
    payload = {"attempt_id": str(attempt_id), "planned": after is not None}
    jobs.enqueue(db, "check_payment", payload, after=after)


def refund(db: Session, refund_id: UUID, after: datetime | None = None) -> None:
    payload = {"refund_id": str(refund_id), "planned": after is not None}
    jobs.enqueue(db, "check_refund", payload, after=after)


def message(db: Session, message_id: UUID, after: datetime | None = None) -> None:
    jobs.enqueue(db, "provider_message", {"message_id": str(message_id)}, after=after)


def settlements(db: Session, account_id: UUID) -> None:
    """The next night. One job for each account and day, however often it is asked for."""
    zone = ZoneInfo(organizations.current(db).time_zone)
    local = clock.now().astimezone(zone)
    day = local.date() if local.time() < NIGHT else local.date() + timedelta(days=1)
    # Accounts are spread over an hour, so that the provider is not asked for all at once.
    at = datetime.combine(day, NIGHT, zone) + timedelta(seconds=account_id.int % 3600)
    key = f"settlements:{account_id}:{day}"
    jobs.enqueue(db, "read_settlements", {"account_id": str(account_id)}, key=key, after=at)


def local_day(at: datetime, zone: str) -> date:
    return at.astimezone(ZoneInfo(zone)).date()
