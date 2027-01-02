"""Tables of data-model.md. Amounts are whole numbers of paise.

The accounting tables can only be added to. Migration 0014 gives the application no right to change
or delete their rows.
"""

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
from sqlalchemy.orm import Mapped, mapped_column

from erp.core.database import Base, Identified, Tenant, Timestamps, tenant_fk

# Staff never choose `online`: only the payment provider causes it (feature 007).
METHODS = "('cash','cheque','upi','card_machine','bank_transfer','online')"


def linked(columns: list[str], table: str, target: list[str], name: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["organization_id", *columns],
        [f"{table}.{c}" for c in ["organization_id", *target]],
        name=name,
    )


def in_school(column: str, table: str, name: str) -> ForeignKeyConstraint:
    return linked(["school_id", column], table, ["school_id", "id"], name)


class Versioned:
    version: Mapped[int] = mapped_column(default=1, server_default="1")


class Caused:
    """Rows that staff record, or that the answer of a payment provider causes without a person."""

    recorded_by: Mapped[UUID | None]
    recorded_at: Mapped[datetime] = mapped_column(server_default=func.now())
    from_provider: Mapped[bool] = mapped_column(default=False, server_default="false")


def caused() -> CheckConstraint:
    return CheckConstraint("(recorded_by IS NULL) = from_provider", name="recorded_by")


class Recorded:
    recorded_by: Mapped[UUID]
    recorded_at: Mapped[datetime] = mapped_column(server_default=func.now())


# Setup


class FeeSettings(Tenant, Versioned, Timestamps, Base):
    __tablename__ = "fee_settings"
    __table_args__ = (
        tenant_fk("school_id", "schools"),
        CheckConstraint("late_per IN ('once','day')", name="late_per"),
        CheckConstraint(
            "(late_amount IS NULL) = (late_grace IS NULL) AND (late_amount IS NULL) ="
            " (late_per IS NULL)",
            name="late_rule",
        ),
    )
    school_id: Mapped[UUID] = mapped_column(primary_key=True)
    receipt_prefix: Mapped[str]
    next_receipt: Mapped[int]
    cheque_return_charge: Mapped[int | None] = mapped_column(BigInteger)
    late_grace: Mapped[int | None]
    late_per: Mapped[str | None]
    late_amount: Mapped[int | None] = mapped_column(BigInteger)
    late_maximum: Mapped[int | None] = mapped_column(BigInteger)


class FeeHead(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "fee_heads"
    __table_args__ = (
        UniqueConstraint("organization_id", "school_id", "id"),
        UniqueConstraint("organization_id", "school_id", "name", name="uq_fee_heads_name"),
        tenant_fk("school_id", "schools"),
        CheckConstraint("applies_to IN ('everyone','new_students','optional')", name="applies_to"),
        CheckConstraint("status IN ('active','inactive')", name="status"),
    )
    school_id: Mapped[UUID]
    name: Mapped[str]
    applies_to: Mapped[str]
    status: Mapped[str] = mapped_column(default="active")
    managed_by: Mapped[str | None]  # "transport": charged by that feature, not by the class plan


class FeePlan(Tenant, Versioned, Timestamps, Base):
    """The version of a year's instalments and amounts."""

    __tablename__ = "fee_plans"
    __table_args__ = (tenant_fk("year_id", "academic_years"),)
    year_id: Mapped[UUID] = mapped_column(primary_key=True)


class FeeInstalment(Identified, Tenant, Timestamps, Base):
    __tablename__ = "fee_instalments"
    __table_args__ = (
        UniqueConstraint("organization_id", "year_id", "id"),
        in_school("year_id", "academic_years", "fk_fee_instalments_year"),
    )
    school_id: Mapped[UUID]
    year_id: Mapped[UUID]
    name: Mapped[str]
    due_on: Mapped[date]


class FeeAmount(Tenant, Base):
    __tablename__ = "fee_amounts"
    __table_args__ = (
        in_school("class_id", "classes", "fk_fee_amounts_class"),
        in_school("fee_head_id", "fee_heads", "fk_fee_amounts_head"),
        linked(
            ["year_id", "instalment_id"],
            "fee_instalments",
            ["year_id", "id"],
            "fk_fee_amounts_instalment",
        ),
        CheckConstraint("amount > 0", name="amount"),
    )
    class_id: Mapped[UUID] = mapped_column(primary_key=True)
    fee_head_id: Mapped[UUID] = mapped_column(primary_key=True)
    instalment_id: Mapped[UUID] = mapped_column(primary_key=True)
    school_id: Mapped[UUID]
    year_id: Mapped[UUID]
    amount: Mapped[int] = mapped_column(BigInteger)


class ConcessionKind(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "concession_kinds"
    __table_args__ = (
        UniqueConstraint("organization_id", "school_id", "id"),
        UniqueConstraint("organization_id", "school_id", "name", name="uq_concession_kinds_name"),
        tenant_fk("school_id", "schools"),
        CheckConstraint("status IN ('active','inactive')", name="status"),
    )
    school_id: Mapped[UUID]
    name: Mapped[str]
    status: Mapped[str] = mapped_column(default="active")


class OptionalFee(Tenant, Base):
    __tablename__ = "optional_fees"
    __table_args__ = (
        tenant_fk("student_id", "students"),
        in_school("year_id", "academic_years", "fk_optional_fees_year"),
        in_school("fee_head_id", "fee_heads", "fk_optional_fees_head"),
    )
    student_id: Mapped[UUID] = mapped_column(primary_key=True)
    year_id: Mapped[UUID] = mapped_column(primary_key=True)
    fee_head_id: Mapped[UUID] = mapped_column(primary_key=True)
    school_id: Mapped[UUID]


# Requests


class FeeRequest(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "fee_requests"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        Index("ix_fee_requests_student", "organization_id", "student_id"),
        Index("ix_fee_requests_school", "organization_id", "school_id", "status"),
        tenant_fk("student_id", "students"),
        in_school("campus_id", "campuses", "fk_fee_requests_campus"),
        in_school("concession_kind_id", "concession_kinds", "fk_fee_requests_kind"),
        # Entries refer to requests as well, so one of the two references is added last.
        ForeignKeyConstraint(
            ["organization_id", "entry_id"],
            ["fee_entries.organization_id", "fee_entries.id"],
            name="fk_fee_requests_organization_id_entry_id",
            use_alter=True,
        ),
        tenant_fk("asked_by", "users"),
        tenant_fk("decided_by", "users"),
        CheckConstraint("kind IN ('concession','reversal','refund')", name="kind"),
        CheckConstraint("status IN ('waiting','approved','refused','withdrawn')", name="status"),
        CheckConstraint("decided_by <> asked_by", name="second_person"),
        CheckConstraint(
            "status NOT IN ('approved','refused') OR decided_by IS NOT NULL", name="decided"
        ),
        CheckConstraint(f"method IN {METHODS}", name="method"),
        CheckConstraint(
            "method IS DISTINCT FROM 'online' OR (kind = 'refund' AND entry_id IS NOT NULL)",
            name="online",
        ),
    )
    school_id: Mapped[UUID]
    campus_id: Mapped[UUID]
    student_id: Mapped[UUID]
    kind: Mapped[str]
    status: Mapped[str] = mapped_column(default="waiting")
    concession_kind_id: Mapped[UUID | None]
    details: Mapped[dict[str, Any]]  # charges, percent in hundredths, later charges, last date
    amount: Mapped[int | None] = mapped_column(BigInteger)
    entry_id: Mapped[UUID | None]
    method: Mapped[str | None]
    reference: Mapped[str | None]
    reason: Mapped[str]
    asked_by: Mapped[UUID]
    decided_by: Mapped[UUID | None]
    decided_at: Mapped[datetime | None]
    note: Mapped[str | None]


class ConcessionGrant(Identified, Tenant, Timestamps, Base):
    """An approved concession that also applies to later charges."""

    __tablename__ = "concession_grants"
    __table_args__ = (
        Index("ix_concession_grants_student", "organization_id", "student_id"),
        tenant_fk("student_id", "students"),
        tenant_fk("request_id", "fee_requests"),
        in_school("year_id", "academic_years", "fk_concession_grants_year"),
        in_school("fee_head_id", "fee_heads", "fk_concession_grants_head"),
        CheckConstraint("(percent IS NULL) <> (amount IS NULL)", name="size"),
    )
    school_id: Mapped[UUID]
    student_id: Mapped[UUID]
    year_id: Mapped[UUID]
    fee_head_id: Mapped[UUID]
    request_id: Mapped[UUID]
    percent: Mapped[int | None]  # hundredths of a percent
    amount: Mapped[int | None] = mapped_column(BigInteger)
    until: Mapped[date | None]


# Accounts: rows are only added


class FeeEntry(Identified, Tenant, Caused, Base):
    __tablename__ = "fee_entries"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "school_id", "student_id", "id"),
        UniqueConstraint("organization_id", "reverses_id", name="uq_fee_entries_reverses"),
        Index(
            "uq_fee_entries_charge",
            "organization_id",
            "school_id",
            "student_id",
            "fee_head_id",
            "instalment_id",
            "attempt",
            unique=True,
            postgresql_where=text("kind = 'charge' AND instalment_id IS NOT NULL"),
        ),
        # Without the organization: migration 0016 explains why.
        Index("ix_fee_entries_day", "school_id", "on"),
        # Balances and overdue lists are read from this index alone.
        Index(
            "ix_fee_entries_account",
            "school_id",
            "student_id",
            postgresql_include=[
                "organization_id",
                "id",
                "kind",
                "amount",
                "due_on",
                "charge_id",
                "reverses_id",
            ],
        ),
        Index(
            "ix_fee_entries_charge",
            "organization_id",
            "charge_id",
            postgresql_where=text("charge_id IS NOT NULL"),
        ),
        tenant_fk("student_id", "students"),
        in_school("campus_id", "campuses", "fk_fee_entries_campus"),
        in_school("fee_head_id", "fee_heads", "fk_fee_entries_head"),
        in_school("year_id", "academic_years", "fk_fee_entries_year"),
        in_school("class_id", "classes", "fk_fee_entries_class"),
        linked(
            ["year_id", "instalment_id"],
            "fee_instalments",
            ["year_id", "id"],
            "fk_fee_entries_instalment",
        ),
        linked(
            ["school_id", "student_id", "charge_id"],
            "fee_entries",
            ["school_id", "student_id", "id"],
            "fk_fee_entries_charge",
        ),
        linked(
            ["school_id", "student_id", "reverses_id"],
            "fee_entries",
            ["school_id", "student_id", "id"],
            "fk_fee_entries_reverses",
        ),
        tenant_fk("request_id", "fee_requests"),
        tenant_fk("collector_id", "users"),
        tenant_fk("recorded_by", "users"),
        CheckConstraint(
            "(kind IN ('charge','late_fee','refund') AND amount > 0)"
            " OR (kind IN ('concession','payment') AND amount < 0)"
            " OR (kind = 'reversal' AND amount <> 0)",
            name="amount",
        ),
        CheckConstraint("(kind = 'reversal') = (reverses_id IS NOT NULL)", name="reversal"),
        CheckConstraint(
            "kind NOT IN ('concession','late_fee') OR charge_id IS NOT NULL", name="charge"
        ),
        CheckConstraint(
            "kind NOT IN ('payment','refund') OR (method IS NOT NULL"
            " AND (collector_id IS NULL) = (method = 'online'))",
            name="money",
        ),
        CheckConstraint(
            "NOT from_provider OR kind = 'reversal' OR method IS NOT DISTINCT FROM 'online'",
            name="from_provider",
        ),
        caused(),
        CheckConstraint(f"method IN {METHODS}", name="method"),
    )
    school_id: Mapped[UUID]
    campus_id: Mapped[UUID]
    student_id: Mapped[UUID]
    kind: Mapped[str]
    amount: Mapped[int] = mapped_column(BigInteger)
    on: Mapped[date]
    fee_head_id: Mapped[UUID | None]
    year_id: Mapped[UUID | None]
    class_id: Mapped[UUID | None]
    instalment_id: Mapped[UUID | None]
    due_on: Mapped[date | None]
    attempt: Mapped[int] = mapped_column(default=0, server_default="0")
    charge_id: Mapped[UUID | None]
    reverses_id: Mapped[UUID | None]
    method: Mapped[str | None]
    reference: Mapped[str | None]
    instrument_date: Mapped[date | None]
    bank: Mapped[str | None]
    payer: Mapped[str | None]
    received_on: Mapped[date | None]
    paid_at: Mapped[datetime | None]  # of an online payment, which is entered when confirmed
    collector_id: Mapped[UUID | None]
    request_id: Mapped[UUID | None]
    reason: Mapped[str | None]
    # Money that was counted when the child was still an applicant. Not counted a second time.
    carried: Mapped[bool] = mapped_column(default=False, server_default="false")


class FeeAllocation(Identified, Tenant, Caused, Base):
    """Money of a payment used for a charge, late fee or refund. Undone by the opposite amount."""

    __tablename__ = "fee_allocations"
    __table_args__ = (
        Index("ix_fee_allocations_charge", "organization_id", "charge_id"),
        Index("ix_fee_allocations_payment", "organization_id", "payment_id"),
        Index("ix_fee_allocations_student", "organization_id", "student_id"),
        linked(
            ["school_id", "student_id", "payment_id"],
            "fee_entries",
            ["school_id", "student_id", "id"],
            "fk_fee_allocations_payment",
        ),
        linked(
            ["school_id", "student_id", "charge_id"],
            "fee_entries",
            ["school_id", "student_id", "id"],
            "fk_fee_allocations_charge",
        ),
        tenant_fk("recorded_by", "users"),
        CheckConstraint("amount <> 0", name="amount"),
        caused(),
    )
    school_id: Mapped[UUID]
    student_id: Mapped[UUID]
    payment_id: Mapped[UUID]
    charge_id: Mapped[UUID]
    amount: Mapped[int] = mapped_column(BigInteger)


class Receipt(Identified, Tenant, Caused, Base):
    __tablename__ = "receipts"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "school_id", "position", name="uq_receipts_position"),
        UniqueConstraint("organization_id", "payment_id", name="uq_receipts_payment"),
        Index("ix_receipts_batch", "organization_id", "batch_id"),
        linked(
            ["school_id", "student_id", "payment_id"],
            "fee_entries",
            ["school_id", "student_id", "id"],
            "fk_receipts_payment",
        ),
        tenant_fk("recorded_by", "users"),
        caused(),
    )
    school_id: Mapped[UUID]
    student_id: Mapped[UUID]
    payment_id: Mapped[UUID]
    batch_id: Mapped[UUID]  # receipts of one family payment
    position: Mapped[int]
    number: Mapped[str]
    content: Mapped[dict[str, Any]]  # as printed
    late_left_out: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    late_reason: Mapped[str | None]


class ReceiptPrint(Identified, Tenant, Recorded, Base):
    __tablename__ = "receipt_prints"
    __table_args__ = (
        Index("ix_receipt_prints_receipt", "organization_id", "receipt_id"),
        tenant_fk("receipt_id", "receipts"),
        tenant_fk("recorded_by", "users"),
    )
    receipt_id: Mapped[UUID]


class ChequeResult(Tenant, Recorded, Base):
    __tablename__ = "cheque_results"
    __table_args__ = (
        tenant_fk("payment_id", "fee_entries"),
        tenant_fk("recorded_by", "users"),
        CheckConstraint("result IN ('cleared','returned')", name="result"),
    )
    payment_id: Mapped[UUID] = mapped_column(primary_key=True)
    result: Mapped[str]
    on: Mapped[date]
    note: Mapped[str | None]


class FeeFollowUp(Identified, Tenant, Recorded, Base):
    __tablename__ = "fee_follow_ups"
    __table_args__ = (
        Index("ix_fee_follow_ups_student", "organization_id", "student_id"),
        tenant_fk("student_id", "students"),
        tenant_fk("school_id", "schools"),
        tenant_fk("recorded_by", "users"),
        CheckConstraint("result IN ('reached','not_reached','wrong_number')", name="result"),
    )
    school_id: Mapped[UUID]
    student_id: Mapped[UUID]
    result: Mapped[str]
    note: Mapped[str | None]
    promised_on: Mapped[date | None]


class DayClosing(Identified, Tenant, Recorded, Base):
    __tablename__ = "day_closings"
    __table_args__ = (
        UniqueConstraint(
            "organization_id", "school_id", "recorded_by", "on", name="uq_day_closings_day"
        ),
        tenant_fk("school_id", "schools"),
        tenant_fk("recorded_by", "users"),
    )
    school_id: Mapped[UUID]
    on: Mapped[date]
    expected: Mapped[dict[str, Any]]
    expected_cash: Mapped[int] = mapped_column(BigInteger)
    counted_cash: Mapped[int] = mapped_column(BigInteger)
    note: Mapped[str | None]


class ApplicantMoney(Identified, Tenant, Caused, Base):
    """A fee that an applicant paid. It is not in any student's account."""

    __tablename__ = "applicant_money"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_applicant_money_id"),
        UniqueConstraint(
            "organization_id", "school_id", "position", name="uq_applicant_money_position"
        ),
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="applicant_money_organization_id_fkey",
        ),
        # By name only: fees do not know the table of applications.
        linked(["application_id"], "applications", ["id"], "fk_applicant_money_application"),
        tenant_fk("collector_id", "users"),
        tenant_fk("recorded_by", "users"),
        Index("ix_applicant_money_application", "organization_id", "application_id"),
        Index("ix_applicant_money_day", "school_id", "on"),
        caused(),
    )
    school_id: Mapped[UUID]
    campus_id: Mapped[UUID]
    application_id: Mapped[UUID]
    kind: Mapped[str]
    amount: Mapped[int] = mapped_column(BigInteger)
    method: Mapped[str]
    reference: Mapped[str | None]
    on: Mapped[date]
    collector_id: Mapped[UUID | None]
    position: Mapped[int]
    number: Mapped[str]
    content: Mapped[dict[str, Any]]


class ApplicantRefund(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "applicant_refunds"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_applicant_refunds_id"),
        CheckConstraint("decided_by <> asked_by", name="two"),
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="applicant_refunds_organization_id_fkey",
        ),
        linked(["money_id"], "applicant_money", ["id"], "fk_applicant_refunds_money"),
        tenant_fk("asked_by", "users"),
        tenant_fk("decided_by", "users"),
    )
    school_id: Mapped[UUID]
    money_id: Mapped[UUID]
    amount: Mapped[int] = mapped_column(BigInteger)
    method: Mapped[str]
    reason: Mapped[str]
    status: Mapped[str]
    asked_by: Mapped[UUID]
    decided_by: Mapped[UUID | None]
    decided_on: Mapped[date | None]
    note: Mapped[str | None]


ADD_ONLY = (
    "applicant_money",
    "fee_entries",
    "fee_allocations",
    "receipts",
    "receipt_prints",
    "cheque_results",
    "fee_follow_ups",
    "day_closings",
)
TABLES = (
    "applicant_money",
    "applicant_refunds",
    "fee_settings",
    "fee_heads",
    "fee_plans",
    "fee_instalments",
    "fee_amounts",
    "concession_kinds",
    "optional_fees",
    "fee_requests",
    "concession_grants",
    *ADD_ONLY,
)
