"""Tables of specs/012-library/data-model.md."""

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import BigInteger, CheckConstraint, Index, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from erp.core.database import Base, Identified, Tenant, Timestamps, tenant_fk

ONE_BORROWER = "num_nonnulls(student_id, staff_id) = 1"
LIVE = ("waiting", "ready")


class Versioned:
    version: Mapped[int] = mapped_column(default=1, server_default="1")


class Settings(Tenant, Versioned, Timestamps, Base):
    __tablename__ = "library_settings"
    __table_args__ = (
        tenant_fk("school_id", "schools"),
        CheckConstraint("hold_days BETWEEN 1 AND 30", name="hold"),
    )
    school_id: Mapped[UUID] = mapped_column(primary_key=True)
    enabled: Mapped[bool] = mapped_column(default=False, server_default="false")
    fee_head_id: Mapped[UUID | None]
    students: Mapped[dict[str, int | None]] = mapped_column(JSONB)
    staff: Mapped[dict[str, int | None]] = mapped_column(JSONB)
    skip_holidays: Mapped[bool] = mapped_column(default=True, server_default="true")
    hold_days: Mapped[int] = mapped_column(default=3, server_default="3")


class Title(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "library_titles"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        tenant_fk("school_id", "schools"),
        Index("ix_library_titles", "organization_id", "school_id", "search_text"),
    )
    school_id: Mapped[UUID]
    name: Mapped[str]
    authors: Mapped[str]
    subject: Mapped[str]
    language: Mapped[str]
    isbn: Mapped[str | None]
    publisher: Mapped[str | None]
    search_text: Mapped[str]


class Copy(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "library_copies"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "school_id", "number", name="uq_copy_number"),
        tenant_fk("school_id", "schools"),
        tenant_fk("title_id", "library_titles"),
        CheckConstraint(
            "state IN ('available','on_loan','held','lost','damaged','withdrawn')", name="state"
        ),
        Index("ix_library_copies", "organization_id", "title_id"),
    )
    school_id: Mapped[UUID]
    campus_id: Mapped[UUID]
    title_id: Mapped[UUID]
    number: Mapped[str]
    state: Mapped[str] = mapped_column(default="available")
    price: Mapped[int | None] = mapped_column(BigInteger)
    reason: Mapped[str | None]


class Loan(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "library_loans"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        tenant_fk("school_id", "schools"),
        tenant_fk("copy_id", "library_copies"),
        tenant_fk("student_id", "students"),
        tenant_fk("staff_id", "staff"),
        CheckConstraint(ONE_BORROWER, name="one_borrower"),
        CheckConstraint("ended_as IN ('returned','lost','damaged')", name="ended_as"),
        Index(
            "uq_library_open_loan",
            "organization_id",
            "copy_id",
            unique=True,
            postgresql_where=text("returned_on IS NULL"),
        ),
        Index("ix_library_loans", "organization_id", "school_id", "returned_on", "due_on"),
    )
    school_id: Mapped[UUID]
    campus_id: Mapped[UUID]
    copy_id: Mapped[UUID]
    student_id: Mapped[UUID | None]
    staff_id: Mapped[UUID | None]
    lent_on: Mapped[date]
    due_on: Mapped[date]
    renewals: Mapped[int] = mapped_column(default=0, server_default="0")
    returned_on: Mapped[date | None]
    ended_as: Mapped[str | None]


class LoanChange(Identified, Tenant, Base):
    """What was changed about a loan, or allowed against the rule. Only added."""

    __tablename__ = "library_loan_changes"
    __table_args__ = (
        tenant_fk("loan_id", "library_loans"),
        tenant_fk("by", "users"),
        Index("ix_library_loan_changes", "organization_id", "loan_id"),
    )
    loan_id: Mapped[UUID]
    what: Mapped[str]
    earlier: Mapped[str | None]
    reason: Mapped[str]
    by: Mapped[UUID]
    at: Mapped[datetime] = mapped_column(server_default=func.now())


class Reservation(Identified, Tenant, Timestamps, Base):
    __tablename__ = "library_reservations"
    __table_args__ = (
        tenant_fk("school_id", "schools"),
        tenant_fk("title_id", "library_titles"),
        tenant_fk("copy_id", "library_copies"),
        tenant_fk("student_id", "students"),
        tenant_fk("staff_id", "staff"),
        CheckConstraint(ONE_BORROWER, name="one_borrower"),
        CheckConstraint("state IN ('waiting','ready','done','cancelled','lapsed')", name="state"),
        Index(
            "uq_library_live_request",
            "organization_id",
            "title_id",
            "campus_id",
            func.coalesce(text("student_id"), text("staff_id")),
            unique=True,
            postgresql_where=text("state IN ('waiting','ready')"),
        ),
        Index("ix_library_reservations", "organization_id", "title_id", "state"),
    )
    school_id: Mapped[UUID]
    campus_id: Mapped[UUID]
    title_id: Mapped[UUID]
    student_id: Mapped[UUID | None]
    staff_id: Mapped[UUID | None]
    asked_on: Mapped[date]
    state: Mapped[str] = mapped_column(default="waiting")
    copy_id: Mapped[UUID | None]
    held_until: Mapped[date | None]


class Charge(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "library_charges"
    __table_args__ = (
        tenant_fk("school_id", "schools"),
        tenant_fk("loan_id", "library_loans"),
        tenant_fk("asked_by", "users"),
        tenant_fk("decided_by", "users"),
        CheckConstraint("amount > 0", name="amount"),
        CheckConstraint("kind IN ('late','lost','damaged')", name="kind"),
        CheckConstraint("state IN ('open','charged','paid','waiting','waived')", name="state"),
        CheckConstraint("decided_by IS NULL OR decided_by <> asked_by", name="second_person"),
        Index("ix_library_charges", "organization_id", "loan_id"),
    )
    school_id: Mapped[UUID]
    campus_id: Mapped[UUID]
    loan_id: Mapped[UUID]
    kind: Mapped[str]
    amount: Mapped[int] = mapped_column(BigInteger)
    on: Mapped[date]
    state: Mapped[str] = mapped_column(default="open")
    fee_entry_id: Mapped[UUID | None]
    asked_by: Mapped[UUID | None]
    decided_by: Mapped[UUID | None]


class StockCheck(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "library_stock_checks"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        tenant_fk("school_id", "schools"),
        tenant_fk("closed_by", "users"),
        Index(
            "uq_library_open_check",
            "organization_id",
            "campus_id",
            unique=True,
            postgresql_where=text("closed_by IS NULL"),
        ),
    )
    school_id: Mapped[UUID]
    campus_id: Mapped[UUID]
    started_on: Mapped[date]
    closed_by: Mapped[UUID | None]
    approved: Mapped[bool] = mapped_column(default=False, server_default="false")
    missing: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default="[]")
    expected: Mapped[int] = mapped_column(default=0, server_default="0")


class StockSeen(Tenant, Base):
    __tablename__ = "library_stock_seen"
    __table_args__ = (
        tenant_fk("check_id", "library_stock_checks"),
        tenant_fk("copy_id", "library_copies"),
    )
    check_id: Mapped[UUID] = mapped_column(primary_key=True)
    copy_id: Mapped[UUID] = mapped_column(primary_key=True)


class Digital(Identified, Tenant, Timestamps, Base):
    __tablename__ = "library_digital"
    __table_args__ = (
        tenant_fk("school_id", "schools"),
        tenant_fk("confirmed_by", "users"),
        CheckConstraint("num_nonnulls(file_key, link) = 1", name="file_or_link"),
        CheckConstraint("staff OR families", name="audience"),
    )
    school_id: Mapped[UUID]
    name: Mapped[str]
    subject: Mapped[str]
    link: Mapped[str | None]
    file_key: Mapped[str | None]
    media_type: Mapped[str | None]
    staff: Mapped[bool]
    families: Mapped[bool]
    confirmed_by: Mapped[UUID]
    removed_at: Mapped[datetime | None]


TABLES = (
    "library_settings",
    "library_titles",
    "library_copies",
    "library_loans",
    "library_loan_changes",
    "library_reservations",
    "library_charges",
    "library_stock_checks",
    "library_stock_seen",
    "library_digital",
)
