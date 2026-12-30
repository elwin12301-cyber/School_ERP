"""Newest-first paging. Identifiers are time-ordered, so the last one seen is the cursor."""

from typing import Annotated, Any
from uuid import UUID

from fastapi import Query
from sqlalchemy import Select
from sqlalchemy.orm import Session

from erp.core.errors import invalid

Cursor = Annotated[str | None, Query()]
Limit = Annotated[int, Query(ge=1, le=100)]


def page[T](
    db: Session, query: Select[T], key: Any, cursor: str | None, limit: int
) -> tuple[list[T], str | None]:
    if cursor:
        try:
            query = query.where(key < UUID(cursor))
        except ValueError:
            raise invalid("cursor", "invalid") from None
    rows = list(db.scalars(query.order_by(key.desc()).limit(limit + 1)))
    more = len(rows) > limit
    rows = rows[:limit]
    return rows, str(getattr(rows[-1], "id")) if more else None  # noqa: B009
