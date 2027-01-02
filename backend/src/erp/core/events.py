"""Says that something happened, so that another module can act on it later (feature 010, R2).

The report is a background job saved with the change itself. The module that saves the change
does not know who listens.
"""

from uuid import UUID

from sqlalchemy.orm import Session

from erp.core import jobs

KIND = "comm_event"


def report(db: Session, event: str, **ids: UUID | str) -> None:
    """Identifiers only, never names or values."""
    jobs.enqueue(db, KIND, {"event": event, **{k: str(v) for k, v in ids.items()}})
