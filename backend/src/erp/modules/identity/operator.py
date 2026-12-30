"""Account changes made from the command line on the server."""

from uuid import UUID

from sqlalchemy.orm import Session

from erp.core.errors import not_found
from erp.modules.access import public as access
from erp.modules.identity import accounts, sessions
from erp.modules.identity import public as identity


def deactivate(db: Session, username: str) -> UUID:
    user = accounts.find(db, username)
    if user is None or user.status == "inactive":
        raise not_found()
    access.ensure_administrator_remains(db, without=user.id)
    user.status = "inactive"
    db.flush()
    sessions.end(db, "deactivated", user_id=user.id)
    return user.id


def reset_mfa(db: Session, username: str) -> UUID:
    user = accounts.find(db, username)
    if user is None:
        raise not_found()
    identity.remove_mfa(db, user.id)
    return user.id
