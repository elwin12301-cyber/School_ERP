"""Safe repeats for creation requests (Idempotency-Key header).

A key is remembered as a finished job row, so it is saved in the same transaction as the result and
is protected by the same row-level security. Responses are never stored: they could hold secrets.
"""

import hashlib
import json
from typing import Annotated, Any
from uuid import UUID, uuid7

from fastapi import Header
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from erp.core.errors import conflict
from erp.core.jobs import Job
from erp.core.tenancy import current_organization

IdempotencyKey = Annotated[str | None, Header(alias="Idempotency-Key", max_length=100)]


def _digest(body: Any) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()


def previous(db: Session, operation: str, key: str | None, body: Any) -> UUID | None:
    """The item created by an earlier identical request, if there was one."""
    if key is None:
        return None
    name = f"request:{operation}:{key}"
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"),
        {"k": f"{current_organization(db)}:{name}"},
    )
    payload = db.scalars(select(Job.payload).where(Job.idempotency_key == name)).one_or_none()
    if payload is None:
        return None
    if payload["body"] != _digest(body):
        raise conflict("conflict")
    return UUID(payload["result"])


def remember(db: Session, operation: str, key: str | None, body: Any, result: UUID) -> None:
    if key is None:
        return
    db.add(
        Job(
            id=uuid7(),
            organization_id=current_organization(db),
            kind="request",
            payload={"body": _digest(body), "result": str(result)},
            status="done",
            idempotency_key=f"request:{operation}:{key}",
        )
    )
    db.flush()
