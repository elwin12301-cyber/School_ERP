"""Removes expired security data. Queued by the first sign-in of each day in an organization."""

from datetime import timedelta
from typing import Any

from sqlalchemy import delete, or_
from sqlalchemy.orm import Session as Db

from erp.core import clock, jobs
from erp.core.settings import get_settings
from erp.modules.identity.models import (
    GoogleFlow,
    KnownDevice,
    Session,
    SignInAttempt,
    UserToken,
)


@jobs.handler("cleanup")
def cleanup(db: Db, _payload: dict[str, Any]) -> None:
    now = clock.now()
    history = now - timedelta(days=get_settings().session_history_days)
    month = now - timedelta(days=30)
    db.execute(delete(GoogleFlow).where(GoogleFlow.expires_at < now - timedelta(days=1)))
    db.execute(delete(UserToken).where(UserToken.expires_at < month))
    db.execute(delete(SignInAttempt).where(SignInAttempt.created_at < history))
    db.execute(delete(Session).where(or_(Session.ended_at < history, Session.expires_at < history)))
    db.execute(delete(KnownDevice).where(KnownDevice.last_seen_at < history))
    db.execute(delete(jobs.Job).where(jobs.Job.status == "done", jobs.Job.created_at < month))
