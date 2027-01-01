"""Sign-in sessions, checked against the database on every request (FR-022, FR-025)."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID, uuid7

from sqlalchemy import select, text, update
from sqlalchemy.orm import Session as Db

from erp.core import clock
from erp.core.tenancy import current_organization
from erp.modules.identity.models import Session, TotpCredential, User
from erp.modules.identity.tokens import hash_token, new_token
from erp.modules.organizations.public import OrganizationInfo

REAUTHENTICATION = timedelta(minutes=10)


@dataclass(frozen=True)
class SessionInfo:
    id: UUID
    stage: str
    reauthenticated_at: datetime | None

    @property
    def recently_confirmed(self) -> bool:
        at = self.reauthenticated_at
        return at is not None and clock.now() - at < REAUTHENTICATION


@dataclass(frozen=True)
class UserInfo:
    id: UUID
    full_name: str
    username: str
    email: str | None
    email_verified: bool
    status: str
    language: str | None
    mfa_enabled: bool
    kind: str = "staff"


def device_label(user_agent: str) -> str:
    """A short readable description. It is a hint for people, never a security check."""
    agent = user_agent.lower()
    browser = next(
        (
            name
            for key, name in (
                ("edg", "Edge"),
                ("opr", "Opera"),
                ("firefox", "Firefox"),
                ("chrome", "Chrome"),
                ("safari", "Safari"),
            )
            if key in agent
        ),
        "Unknown browser",
    )
    system = next(
        (
            name
            for key, name in (
                ("android", "Android"),
                ("iphone", "iPhone"),
                ("ipad", "iPad"),
                ("windows", "Windows"),
                ("mac os", "macOS"),
                ("linux", "Linux"),
            )
            if key in agent
        ),
        "unknown device",
    )
    return f"{browser} on {system}"


def organization_of(db: Db, token: str) -> UUID | None:
    return db.execute(
        text("SELECT organization_by_session(:hash)"), {"hash": hash_token(token)}
    ).scalar()


def create(
    db: Db,
    user_id: UUID,
    organization: OrganizationInfo,
    *,
    stage: str,
    method: str,
    ip: str,
    user_agent: str,
) -> str:
    token = new_token()
    now = clock.now()
    db.add(
        Session(
            id=uuid7(),
            organization_id=organization.id,
            user_id=user_id,
            token_hash=hash_token(token),
            stage=stage,
            method=method,
            created_at=now,
            last_seen_at=now,
            reauthenticated_at=now if stage == "full" else None,
            expires_at=now + timedelta(minutes=organization.max_session_minutes),
            ip_address=ip,
            device_label=device_label(user_agent),
        )
    )
    db.flush()
    return token


def user_info(user: User, mfa_enabled: bool) -> UserInfo:
    return UserInfo(
        id=user.id,
        full_name=user.full_name,
        username=user.username,
        email=user.email,
        email_verified=user.email_verified_at is not None,
        status=user.status,
        language=user.language,
        mfa_enabled=mfa_enabled,
        kind=user.kind,
    )


def load(db: Db, token: str, organization: OrganizationInfo) -> tuple[SessionInfo, UserInfo] | None:
    row = db.execute(
        select(Session, User, TotpCredential.confirmed_at)
        .join(User, User.id == Session.user_id)
        .outerjoin(TotpCredential, TotpCredential.user_id == User.id)
        .where(Session.token_hash == hash_token(token))
    ).one_or_none()
    if row is None:
        return None
    session, user, mfa_confirmed = row
    now = clock.now()
    # The current settings apply, so a stricter limit takes effect immediately.
    longest = session.created_at + timedelta(minutes=organization.max_session_minutes)
    idle = session.last_seen_at + timedelta(minutes=organization.idle_minutes)
    if (
        session.ended_at is not None
        or user.status == "inactive"
        or now >= min(session.expires_at, longest, idle)
    ):
        return None
    if now - session.last_seen_at >= timedelta(minutes=1):
        session.last_seen_at = now
    return (
        SessionInfo(session.id, session.stage, session.reauthenticated_at),
        user_info(user, mfa_confirmed is not None),
    )


def advance(db: Db, session_id: UUID, stage: str) -> str:
    """Move to a new stage under a new token, so an earlier token gains nothing."""
    token = new_token()
    session = db.get_one(Session, session_id)
    session.stage = stage
    session.token_hash = hash_token(token)
    if stage == "full":
        session.reauthenticated_at = clock.now()
    db.flush()
    return token


def confirm_identity(db: Db, session_id: UUID) -> None:
    db.get_one(Session, session_id).reauthenticated_at = clock.now()


def end(
    db: Db,
    reason: str,
    *,
    user_id: UUID | None = None,
    session_id: UUID | None = None,
    except_id: UUID | None = None,
) -> int:
    """End sessions. With no user or session given, ends all in the organization."""
    query = update(Session).where(
        Session.organization_id == current_organization(db), Session.ended_at.is_(None)
    )
    if user_id:
        query = query.where(Session.user_id == user_id)
    if session_id:
        query = query.where(Session.id == session_id)
    if except_id:
        query = query.where(Session.id != except_id)
    result = db.execute(
        query.values(ended_at=clock.now(), end_reason=reason)
        .returning(Session.id)
        .execution_options(synchronize_session=False)
    )
    return len(result.all())


def active(db: Db, user_id: UUID, organization: OrganizationInfo) -> list[Session]:
    now = clock.now()
    return list(
        db.scalars(
            select(Session)
            .where(
                Session.user_id == user_id,
                Session.stage == "full",
                Session.ended_at.is_(None),
                Session.expires_at > now,
                Session.created_at > now - timedelta(minutes=organization.max_session_minutes),
                Session.last_seen_at > now - timedelta(minutes=organization.idle_minutes),
            )
            .order_by(Session.last_seen_at.desc())
        )
    )
