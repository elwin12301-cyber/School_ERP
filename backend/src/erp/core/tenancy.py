"""Organization context.

The organization is set for one transaction only. A pooled connection therefore cannot carry it into
the next request, and without it the database returns no customer rows.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

from sqlalchemy import event, text
from sqlalchemy.orm import Session

from erp.core.database import Role, engine

KEY = "organization_id"


def open_session(role: Role = "app") -> Session:
    return Session(engine(role), expire_on_commit=False)


def set_organization(db: Session, organization_id: UUID) -> None:
    db.flush()
    db.execute(
        text("SELECT set_config('app.organization_id', :id, true)"), {"id": str(organization_id)}
    )
    db.info[KEY] = organization_id


def current_organization(db: Session) -> UUID:
    value = db.info.get(KEY)
    if not isinstance(value, UUID):
        raise RuntimeError("no organization context")
    return value


@event.listens_for(Session, "after_transaction_end")
def _forget_organization(db: Session, transaction: object) -> None:
    if getattr(transaction, "parent", None) is None:
        db.info.pop(KEY, None)


@contextmanager
def organization_context(db: Session, organization_id: UUID) -> Iterator[None]:
    """Temporarily work on another organization. Used only by platform administration."""
    previous = current_organization(db)
    set_organization(db, organization_id)
    yield
    # On error the whole transaction is rolled back, so there is nothing to restore.
    set_organization(db, previous)


@contextmanager
def tenant_transaction(organization_id: UUID, role: Role = "app") -> Iterator[Session]:
    with open_session(role) as db, db.begin():
        set_organization(db, organization_id)
        yield db
