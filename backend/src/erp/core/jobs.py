"""Background jobs in PostgreSQL, queued in the same transaction as the change behind them."""

import logging
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import CheckConstraint, ForeignKey, Index, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Mapped, Session, mapped_column

from erp.core import clock
from erp.core.database import Base, Identified, Tenant
from erp.core.logging import log_context
from erp.core.tenancy import current_organization, open_session, tenant_transaction

log = logging.getLogger("erp.jobs")
MAX_ATTEMPTS = 5


class Job(Identified, Tenant, Base):
    __tablename__ = "jobs"
    __table_args__ = (
        UniqueConstraint("organization_id", "idempotency_key"),
        CheckConstraint("status IN ('queued','running','done','failed')", name="status"),
        Index(
            "ix_jobs_ready", "run_after", postgresql_where=text("status IN ('queued','running')")
        ),
    )
    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    kind: Mapped[str]
    payload: Mapped[dict[str, Any]]  # identifiers only, never tokens or passwords
    status: Mapped[str] = mapped_column(default="queued")
    attempts: Mapped[int] = mapped_column(default=0)
    run_after: Mapped[datetime] = mapped_column(server_default=func.now())
    locked_at: Mapped[datetime | None]
    last_error: Mapped[str | None]
    idempotency_key: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


Handler = Callable[[Session, dict[str, Any]], None]
_handlers: dict[str, Handler] = {}


def handler(kind: str) -> Callable[[Handler], Handler]:
    def register(fn: Handler) -> Handler:
        _handlers[kind] = fn
        return fn

    return register


_given_up: dict[str, Handler] = {}


def given_up(kind: str) -> Callable[[Handler], Handler]:
    """Called when the last attempt has failed, so that people do not wait for ever."""

    def register(fn: Handler) -> Handler:
        _given_up[kind] = fn
        return fn

    return register


def enqueue(
    db: Session,
    kind: str,
    payload: dict[str, Any],
    key: str | None = None,
    after: datetime | None = None,
) -> None:
    """Queue a job, to run at once or not before `after`."""
    db.execute(
        insert(Job)
        .values(
            id=uuid7(),
            organization_id=current_organization(db),
            kind=kind,
            payload=payload,
            status="queued",
            attempts=0,
            idempotency_key=key,
            **({"run_after": after} if after else {}),
        )
        .on_conflict_do_nothing()
    )


def run_next() -> bool:
    """Run one job in its organization's context. Returns False when none is ready."""
    with open_session() as db, db.begin():
        row = db.execute(text("SELECT job_id, job_organization FROM claim_next_job()")).one()
    if row.job_id is None:
        return False
    context = log_context.set({"organization_id": row.job_organization, "job_id": row.job_id})
    try:
        with tenant_transaction(row.job_organization) as db:
            job = db.get_one(Job, row.job_id)
            _handlers[job.kind](db, job.payload)
            job.status = "done"
            job.last_error = None
    except Exception as error:
        log.exception("job failed")
        with tenant_transaction(row.job_organization) as db:
            job = db.get_one(Job, row.job_id)
            job.last_error = type(error).__name__
            job.status = "failed" if job.attempts >= MAX_ATTEMPTS else "queued"
            job.run_after = clock.now() + timedelta(seconds=10 * 3**job.attempts)
            if job.status == "failed" and job.kind in _given_up:
                _given_up[job.kind](db, job.payload)
    finally:
        log_context.reset(context)
    return True
