"""What other modules may use from organizations."""

from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID, uuid7

from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session

from erp.core import paging
from erp.core.errors import conflict, not_found
from erp.core.tenancy import current_organization
from erp.modules.organizations.models import Campus, Organization, School

PLATFORM_ID = UUID("00000000-0000-7000-8000-000000000001")
PLATFORM_SLUG = "admin"


@dataclass(frozen=True)
class OrganizationInfo:
    id: UUID
    kind: str
    slug: str
    name: str
    status: str
    default_language: str
    time_zone: str
    google_enabled: bool
    google_domains: tuple[str, ...]
    idle_minutes: int
    max_session_minutes: int
    logo_file_key: str | None

    @property
    def is_platform(self) -> bool:
        return self.kind == "platform"


@dataclass(frozen=True)
class Hierarchy:
    """Schools and campuses that exist, and those where work is currently allowed."""

    school_names: dict[UUID, str]
    campus_schools: dict[UUID, UUID]
    active_schools: frozenset[UUID]
    active_campuses: frozenset[UUID]


def find_by_slug(db: Session, slug: str) -> UUID | None:
    return db.execute(
        text("SELECT organization_id FROM organization_by_slug(:slug)"), {"slug": slug}
    ).scalar()


def current(db: Session, *, lock: bool = False) -> OrganizationInfo:
    query = select(Organization).where(Organization.id == current_organization(db))
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    row = db.execute(query).scalar_one()
    return OrganizationInfo(
        id=row.id,
        kind=row.kind,
        slug=row.slug,
        name=row.name,
        status=row.status,
        default_language=row.default_language,
        time_zone=row.time_zone,
        google_enabled=row.google_enabled,
        google_domains=tuple(row.google_domains),
        idle_minutes=row.idle_minutes,
        max_session_minutes=row.max_session_minutes,
        logo_file_key=row.logo_file_key,
    )


def hierarchy(db: Session) -> Hierarchy:
    rows = db.execute(
        select(School.id, School.name, School.status, Campus.id, Campus.status).outerjoin(
            Campus, Campus.school_id == School.id
        )
    ).all()
    return Hierarchy(
        school_names={r[0]: r[1] for r in rows},
        campus_schools={r[3]: r[0] for r in rows if r[3]},
        active_schools=frozenset(r[0] for r in rows if r[2] == "active"),
        active_campuses=frozenset(r[3] for r in rows if r[4] == "active" and r[2] == "active"),
    )


def campus_names(db: Session, ids: Collection[UUID]) -> dict[UUID, str]:
    return dict(db.execute(select(Campus.id, Campus.name).where(Campus.id.in_(ids))).tuples().all())


@dataclass(frozen=True)
class SchoolSummary:
    id: UUID
    name: str
    status: str


@dataclass(frozen=True)
class OrganizationSummary:
    id: UUID
    slug: str
    name: str
    status: str
    status_reason: str | None
    created_at: datetime


def _summary(row: Organization) -> OrganizationSummary:
    return OrganizationSummary(
        row.id, row.slug, row.name, row.status, row.status_reason, row.created_at
    )


# The functions below work only on the platform administration connection. The application's own
# database role has no privilege to create organizations or change their status.


def list_customers(
    db: Session, q: str | None, status: str | None, cursor: str | None, limit: int
) -> tuple[list[OrganizationSummary], str | None]:
    query = select(Organization).where(Organization.kind == "customer")
    if q:
        term = "%" + q.lower().replace("\\", r"\\").replace("%", r"\%").replace("_", r"\_") + "%"
        query = query.where(
            or_(func.lower(Organization.name).like(term), Organization.slug.like(term))
        )
    if status:
        query = query.where(Organization.status == status)
    rows, following = paging.page(db, query, Organization.id, cursor, limit)
    return [_summary(r) for r in rows], following


def _customer(db: Session, organization_id: UUID, *, lock: bool = False) -> Organization:
    query = select(Organization).where(
        Organization.id == organization_id, Organization.kind == "customer"
    )
    row = db.scalars(query.with_for_update() if lock else query).one_or_none()
    if row is None:
        raise not_found()
    return row


def get_customer(db: Session, organization_id: UUID) -> OrganizationSummary:
    return _summary(_customer(db, organization_id))


def create_customer(
    db: Session, organization_id: UUID, slug: str, name: str, language: str, time_zone: str
) -> None:
    db.add(
        Organization(
            id=organization_id,
            slug=slug,
            name=name,
            default_language=language,
            time_zone=time_zone,
        )
    )
    db.flush()


def create_first_school(db: Session, name: str, campus_name: str) -> UUID:
    organization_id = current_organization(db)
    school = School(id=uuid7(), organization_id=organization_id, name=name)
    db.add(school)
    db.flush()
    db.add(
        Campus(id=uuid7(), organization_id=organization_id, school_id=school.id, name=campus_name)
    )
    db.flush()
    return school.id


def set_customer_status(db: Session, organization_id: UUID, status: str, reason: str) -> str:
    row = _customer(db, organization_id, lock=True)
    old = row.status
    if old == status:
        raise conflict("status_conflict")
    row.status = status
    row.status_reason = reason if status == "suspended" else None
    db.flush()
    return old


def school_summaries(db: Session) -> list[SchoolSummary]:
    rows = db.scalars(select(School).order_by(School.name))
    return [SchoolSummary(r.id, r.name, r.status) for r in rows]


def set_school_suspension(db: Session, school_id: UUID, suspended: bool, reason: str) -> str:
    row = db.scalars(select(School).where(School.id == school_id).with_for_update()).one_or_none()
    if row is None:
        raise not_found()
    old = row.status
    if (old == "suspended") == suspended:
        raise conflict("status_conflict")
    row.status = "suspended" if suspended else "active"
    row.status_reason = reason if suspended else None
    db.flush()
    return old
