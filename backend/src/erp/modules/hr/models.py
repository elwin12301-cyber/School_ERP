"""Tables of data-model.md. Amounts are whole paise, and days of leave are hundredths."""

from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from erp.core.database import Base, Identified, Tenant, Timestamps, tenant_fk

GENDERS = "('female','male','other','not_stated')"
EMPLOYMENT = "('permanent','probation','contract','part_time')"
DAY_STATES = "('present','absent','half','late')"
LEAVE_STATES = "('waiting','approved','refused','withdrawn','cancelled')"
RATE_KINDS = "('fund','insurance','professional_tax')"


def linked(columns: list[str], table: str, target: list[str], name: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["organization_id", *columns],
        [f"{table}.{c}" for c in ["organization_id", *target]],
        name=name,
    )


def of_staff(name: str) -> ForeignKeyConstraint:
    return linked(["staff_id"], "staff", ["id"], name)


def paise() -> Mapped[int]:
    return mapped_column(BigInteger)


class Versioned:
    version: Mapped[int] = mapped_column(default=1, server_default="1")


class StaffSettings(Tenant, Versioned, Timestamps, Base):
    __tablename__ = "hr_settings"
    __table_args__ = (
        tenant_fk("school_id", "schools"),
        CheckConstraint("leave_year_month BETWEEN 1 AND 12", name="leave_year_month"),
        CheckConstraint("day_basis IN ('month','thirty','twenty_six')", name="day_basis"),
    )
    school_id: Mapped[UUID] = mapped_column(primary_key=True)
    enabled: Mapped[bool] = mapped_column(default=False, server_default="false")
    leave_year_month: Mapped[int] = mapped_column(default=4, server_default="4")
    number_prefix: Mapped[str] = mapped_column(default="EMP", server_default="EMP")
    next_number: Mapped[int] = mapped_column(default=1, server_default="1")
    # Days of the week that are off, Monday being 1.
    teaching_offs: Mapped[list[int]] = mapped_column(JSONB, server_default=text("'[7]'::jsonb"))
    other_offs: Mapped[list[int]] = mapped_column(JSONB, server_default=text("'[7]'::jsonb"))
    day_basis: Mapped[str] = mapped_column(default="month", server_default="month")


class Staff(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "staff"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "school_id", "id"),
        UniqueConstraint("organization_id", "school_id", "employee_number", name="uq_staff_number"),
        UniqueConstraint("organization_id", "user_id", name="uq_staff_account"),
        linked(["school_id", "campus_id"], "campuses", ["school_id", "id"], "fk_staff_campus"),
        tenant_fk("user_id", "users"),
        CheckConstraint(f"gender IN {GENDERS}", name="gender"),
        CheckConstraint(f"employment_type IN {EMPLOYMENT}", name="employment_type"),
        CheckConstraint("left_on IS NULL OR left_on >= joined_on", name="left"),
        Index("ix_staff_school", "organization_id", "school_id", "search_name"),
    )
    school_id: Mapped[UUID]
    campus_id: Mapped[UUID]
    user_id: Mapped[UUID | None]
    employee_number: Mapped[str]
    full_name: Mapped[str]
    search_name: Mapped[str]
    born_on: Mapped[date]
    gender: Mapped[str]
    phone: Mapped[str]
    email: Mapped[str | None]
    address: Mapped[str | None]
    emergency_name: Mapped[str | None]
    emergency_phone: Mapped[str | None]
    teaching: Mapped[bool]
    designation: Mapped[str]
    department: Mapped[str | None]
    employment_type: Mapped[str]
    joined_on: Mapped[date]
    qualifications: Mapped[str | None]
    earlier_work: Mapped[str | None]
    weekly_offs: Mapped[list[int] | None] = mapped_column(JSONB(none_as_null=True))
    left_on: Mapped[date | None]
    leaving_reason: Mapped[str | None]
    hand_back: Mapped[str | None]


class StaffPrivate(Tenant, Versioned, Timestamps, Base):
    """Numbers that only payroll needs. Each is encrypted with the server's key (R6)."""

    __tablename__ = "staff_private"
    __table_args__ = (of_staff("fk_staff_private_staff"),)
    staff_id: Mapped[UUID] = mapped_column(primary_key=True)
    pan: Mapped[bytes | None]
    bank_account: Mapped[bytes | None]
    bank_code: Mapped[bytes | None]
    fund_number: Mapped[bytes | None]
    insurance_number: Mapped[bytes | None]


class StaffCorrection(Identified, Tenant, Base):
    __tablename__ = "staff_corrections"
    __table_args__ = (
        of_staff("fk_staff_corrections_staff"),
        tenant_fk("decided_by", "users"),
        Index("ix_staff_corrections", "organization_id", "staff_id"),
    )
    staff_id: Mapped[UUID]
    text: Mapped[str]
    asked_at: Mapped[datetime] = mapped_column(server_default=func.now())
    decided_by: Mapped[UUID | None]
    accepted: Mapped[bool | None]
    note: Mapped[str | None]


class StaffDocument(Identified, Tenant, Base):
    __tablename__ = "staff_documents"
    __table_args__ = (
        of_staff("fk_staff_documents_staff"),
        tenant_fk("added_by", "users"),
        Index("ix_staff_documents", "organization_id", "staff_id"),
    )
    staff_id: Mapped[UUID]
    kind: Mapped[str]
    file_key: Mapped[str]
    media_type: Mapped[str]
    size: Mapped[int]
    expires_on: Mapped[date | None]
    added_by: Mapped[UUID]
    added_at: Mapped[datetime] = mapped_column(server_default=func.now())


class LeaveType(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "leave_types"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "school_id", "name", name="uq_leave_types_name"),
        tenant_fk("school_id", "schools"),
        CheckConstraint("days_per_year >= 0 AND carry_over >= 0", name="days"),
    )
    school_id: Mapped[UUID]
    name: Mapped[str]
    days_per_year: Mapped[int]
    carry_over: Mapped[int]
    half_days: Mapped[bool]
    paid: Mapped[bool]
    active: Mapped[bool]


class StaffLeave(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "leave_requests_staff"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        of_staff("fk_staff_leave_staff"),
        linked(["type_id"], "leave_types", ["id"], "fk_staff_leave_type"),
        tenant_fk("asked_by", "users"),
        tenant_fk("decided_by", "users"),
        CheckConstraint(f"status IN {LEAVE_STATES}", name="status"),
        CheckConstraint("last_day >= first_day", name="dates"),
        CheckConstraint("decided_by <> asked_by", name="second_person"),
        Index("ix_staff_leave", "organization_id", "staff_id", "first_day"),
    )
    school_id: Mapped[UUID]
    staff_id: Mapped[UUID]
    type_id: Mapped[UUID]
    first_day: Mapped[date]
    last_day: Mapped[date]
    half: Mapped[bool]
    days: Mapped[int]
    unpaid_days: Mapped[int] = mapped_column(default=0, server_default="0")
    reason: Mapped[str | None]
    status: Mapped[str] = mapped_column(default="waiting", server_default="waiting")
    asked_by: Mapped[UUID]
    decided_by: Mapped[UUID | None]
    decided_at: Mapped[datetime | None]
    note: Mapped[str | None]


class LeaveEntry(Identified, Tenant, Base):
    """Only added. A balance is the sum."""

    __tablename__ = "leave_entries"
    __table_args__ = (
        of_staff("fk_leave_entries_staff"),
        linked(["type_id"], "leave_types", ["id"], "fk_leave_entries_type"),
        linked(["request_id"], "leave_requests_staff", ["id"], "fk_leave_entries_request"),
        tenant_fk("by", "users"),
        CheckConstraint("kind IN ('grant','carried','taken','returned','adjusted')", name="kind"),
        Index("ix_leave_entries", "organization_id", "staff_id", "leave_year"),
        Index(
            "uq_leave_entries_grant",
            "organization_id",
            "staff_id",
            "type_id",
            "leave_year",
            "kind",
            unique=True,
            postgresql_where=text("kind IN ('grant','carried')"),
        ),
    )
    staff_id: Mapped[UUID]
    type_id: Mapped[UUID]
    leave_year: Mapped[int]
    days: Mapped[int]
    kind: Mapped[str]
    request_id: Mapped[UUID | None]
    reason: Mapped[str | None]
    by: Mapped[UUID | None]
    at: Mapped[datetime] = mapped_column(server_default=func.now())


class StaffDay(Tenant, Versioned, Timestamps, Base):
    __tablename__ = "staff_days"
    __table_args__ = (
        of_staff("fk_staff_days_staff"),
        tenant_fk("recorded_by", "users"),
        CheckConstraint(f"status IN {DAY_STATES}", name="status"),
        Index("ix_staff_days_on", "organization_id", "on"),
    )
    staff_id: Mapped[UUID] = mapped_column(primary_key=True)
    on: Mapped[date] = mapped_column(primary_key=True)
    status: Mapped[str]
    recorded_by: Mapped[UUID]


class StaffDayChange(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "staff_day_changes"
    __table_args__ = (
        of_staff("fk_staff_day_changes_staff"),
        tenant_fk("asked_by", "users"),
        tenant_fk("decided_by", "users"),
        CheckConstraint(f"new IN {DAY_STATES}", name="new"),
        CheckConstraint("decided_by <> asked_by", name="second_person"),
        Index("ix_staff_day_changes", "organization_id", "staff_id", "on"),
    )
    school_id: Mapped[UUID]
    staff_id: Mapped[UUID]
    on: Mapped[date]
    old: Mapped[str | None]
    new: Mapped[str]
    reason: Mapped[str]
    asked_by: Mapped[UUID]
    decided_by: Mapped[UUID | None]
    approved: Mapped[bool | None]
    note: Mapped[str | None]


class AttendanceMonth(Identified, Tenant, Base):
    """A month that was closed."""

    __tablename__ = "attendance_months"
    __table_args__ = (
        UniqueConstraint(
            "organization_id", "school_id", "campus_id", "month", name="uq_attendance_months"
        ),
        linked(["school_id", "campus_id"], "campuses", ["school_id", "id"], "fk_am_campus"),
        tenant_fk("closed_by", "users"),
    )
    school_id: Mapped[UUID]
    campus_id: Mapped[UUID]
    month: Mapped[date]
    closed_by: Mapped[UUID]
    at: Mapped[datetime] = mapped_column(server_default=func.now())


class SalaryPart(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "salary_parts"
    __table_args__ = (
        UniqueConstraint("organization_id", "school_id", "name", name="uq_salary_parts_name"),
        tenant_fk("school_id", "schools"),
        CheckConstraint("kind IN ('earning','deduction')", name="kind"),
    )
    school_id: Mapped[UUID]
    name: Mapped[str]
    kind: Mapped[str]
    wage: Mapped[bool]  # counts for the wage base of the provident fund
    active: Mapped[bool]


class Salary(Identified, Tenant, Base):
    """Only added. The latest row that is not after a day is in force."""

    __tablename__ = "salaries"
    __table_args__ = (
        of_staff("fk_salaries_staff"),
        tenant_fk("by", "users"),
        Index("ix_salaries", "organization_id", "staff_id", "from_day"),
    )
    staff_id: Mapped[UUID]
    from_day: Mapped[date]
    lines: Mapped[list[Any]] = mapped_column(JSONB)  # [{part_id, amount}]
    by: Mapped[UUID]
    at: Mapped[datetime] = mapped_column(server_default=func.now())


class RateSet(Identified, Tenant, Base):
    """Only added."""

    __tablename__ = "rate_sets"
    __table_args__ = (
        tenant_fk("school_id", "schools"),
        tenant_fk("confirmed_by", "users"),
        CheckConstraint(f"kind IN {RATE_KINDS}", name="kind"),
        Index("ix_rate_sets", "organization_id", "school_id", "kind", "from_day"),
    )
    school_id: Mapped[UUID]
    kind: Mapped[str]
    from_day: Mapped[date]
    data: Mapped[dict[str, Any]]
    confirmed_by: Mapped[UUID]
    at: Mapped[datetime] = mapped_column(server_default=func.now())


class Advance(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "advances"
    __table_args__ = (
        of_staff("fk_advances_staff"),
        CheckConstraint("amount > 0 AND monthly > 0", name="amounts"),
        Index("ix_advances", "organization_id", "staff_id"),
    )
    staff_id: Mapped[UUID]
    amount: Mapped[int] = paise()
    monthly: Mapped[int] = paise()
    given_on: Mapped[date]
    reason: Mapped[str]
    closed: Mapped[bool] = mapped_column(default=False, server_default="false")


class PayrollMonth(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "payroll_months"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "school_id", "month", name="uq_payroll_months"),
        tenant_fk("school_id", "schools"),
        tenant_fk("prepared_by", "users"),
        tenant_fk("approved_by", "users"),
        CheckConstraint("status IN ('draft','approved','paid')", name="status"),
        CheckConstraint("approved_by <> prepared_by", name="second_person"),
        CheckConstraint("status = 'draft' OR approved_by IS NOT NULL", name="approved"),
    )
    school_id: Mapped[UUID]
    month: Mapped[date]
    status: Mapped[str] = mapped_column(default="draft", server_default="draft")
    prepared_by: Mapped[UUID]
    approved_by: Mapped[UUID | None]
    approved_at: Mapped[datetime | None]
    paid_on: Mapped[date | None]
    method: Mapped[str | None]
    reference: Mapped[str | None]


class MonthInput(Tenant, Base):
    __tablename__ = "month_inputs"
    __table_args__ = (
        linked(["month_id"], "payroll_months", ["id"], "fk_month_inputs_month"),
        of_staff("fk_month_inputs_staff"),
    )
    month_id: Mapped[UUID] = mapped_column(primary_key=True)
    staff_id: Mapped[UUID] = mapped_column(primary_key=True)
    income_tax: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    adjustment: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    adjustment_reason: Mapped[str | None]
    advance_amount: Mapped[int | None] = mapped_column(BigInteger)


class Slip(Identified, Tenant, Base):
    __tablename__ = "slips"
    __table_args__ = (
        UniqueConstraint("organization_id", "month_id", "staff_id", name="uq_slips_person"),
        linked(["month_id"], "payroll_months", ["id"], "fk_slips_month"),
        of_staff("fk_slips_staff"),
        CheckConstraint("net = gross - deductions AND net >= 0", name="net"),
        Index("ix_slips_staff", "organization_id", "staff_id"),
    )
    month_id: Mapped[UUID]
    staff_id: Mapped[UUID]
    days_paid: Mapped[int]
    days_unpaid: Mapped[int]
    lines: Mapped[list[Any]] = mapped_column(JSONB)
    gross: Mapped[int] = paise()
    deductions: Mapped[int] = paise()
    net: Mapped[int] = paise()
    employer: Mapped[int] = paise()


class Letter(Identified, Tenant, Base):
    """Only added, with the text as it was issued."""

    __tablename__ = "letters"
    __table_args__ = (
        UniqueConstraint("organization_id", "school_id", "number", name="uq_letters_number"),
        of_staff("fk_letters_staff"),
        tenant_fk("school_id", "schools"),
        tenant_fk("by", "users"),
        CheckConstraint("kind IN ('experience','relieving')", name="kind"),
    )
    school_id: Mapped[UUID]
    staff_id: Mapped[UUID]
    kind: Mapped[str]
    number: Mapped[str]
    content: Mapped[dict[str, Any]]
    by: Mapped[UUID]
    at: Mapped[datetime] = mapped_column(server_default=func.now())


ADD_ONLY = ("leave_entries", "salaries", "rate_sets", "letters")
TABLES = (
    "hr_settings",
    "staff",
    "staff_private",
    "staff_corrections",
    "staff_documents",
    "leave_types",
    "leave_requests_staff",
    "leave_entries",
    "staff_days",
    "staff_day_changes",
    "attendance_months",
    "salary_parts",
    "salaries",
    "rate_sets",
    "advances",
    "payroll_months",
    "month_inputs",
    "slips",
    "letters",
)
