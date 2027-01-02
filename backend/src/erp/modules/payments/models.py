"""Tables of data-model.md. Amounts are whole numbers of paise.

No table holds a card number, a UPI address, a bank account of a family or a readable secret.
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


def linked(columns: list[str], table: str, target: list[str], name: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["organization_id", *columns],
        [f"{table}.{c}" for c in ["organization_id", *target]],
        name=name,
    )


def account_of_school(name: str) -> ForeignKeyConstraint:
    return linked(["school_id", "account_id"], "payment_accounts", ["school_id", "id"], name)


class Versioned:
    version: Mapped[int] = mapped_column(default=1, server_default="1")


class PaymentAccount(Identified, Tenant, Versioned, Timestamps, Base):
    """A school's own account with a provider. Replaced ones stay, so that refunds still work."""

    __tablename__ = "payment_accounts"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "school_id", "id"),
        Index(
            "uq_payment_accounts_current",
            "organization_id",
            "school_id",
            unique=True,
            postgresql_where=text("status <> 'replaced'"),
        ),
        tenant_fk("school_id", "schools"),
        CheckConstraint("provider IN ('razorpay','invented')", name="provider"),
        CheckConstraint("status IN ('unchecked','working','replaced')", name="status"),
        CheckConstraint(
            "(earlier_message_secret IS NULL) = (earlier_until IS NULL)", name="earlier"
        ),
    )
    school_id: Mapped[UUID]
    provider: Mapped[str]
    key_id: Mapped[str]
    key_secret: Mapped[bytes]  # this and the next two are encrypted
    message_secret: Mapped[bytes]
    earlier_message_secret: Mapped[bytes | None]
    earlier_until: Mapped[datetime | None]
    test: Mapped[bool]
    status: Mapped[str]
    checked_at: Mapped[datetime | None]


class PaymentSettings(Tenant, Versioned, Timestamps, Base):
    __tablename__ = "payment_settings"
    __table_args__ = (
        tenant_fk("school_id", "schools"),
        CheckConstraint("lowest_amount > 0", name="lowest_amount"),
    )
    school_id: Mapped[UUID] = mapped_column(primary_key=True)
    online: Mapped[bool]
    part_payments: Mapped[bool]
    lowest_amount: Mapped[int | None] = mapped_column(BigInteger)


class PaymentAttempt(Identified, Tenant, Base):
    """A guardian starts to pay. A confirmed attempt never changes again (migration 0020)."""

    __tablename__ = "payment_attempts"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "account_id", "id"),
        UniqueConstraint(
            "organization_id", "account_id", "order_id", name="uq_payment_attempts_order"
        ),
        Index("ix_payment_attempts_student", "organization_id", "student_id"),
        Index("ix_payment_attempts_school", "organization_id", "school_id", "started_at"),
        Index("ix_payment_attempts_application", "organization_id", "application_id"),
        tenant_fk("application_id", "applications"),
        CheckConstraint(
            "(student_id IS NULL) <> (application_id IS NULL)"
            " AND (user_id IS NULL) = (student_id IS NULL)",
            name="payer",
        ),
        account_of_school("fk_payment_attempts_account"),
        tenant_fk("student_id", "students"),
        tenant_fk("user_id", "users"),
        CheckConstraint("amount > 0", name="amount"),
        CheckConstraint("status IN ('started','confirmed','failed','expired')", name="status"),
    )
    account_id: Mapped[UUID]
    school_id: Mapped[UUID]
    student_id: Mapped[UUID | None]  # a student pays dues, an applicant a fee of admission
    user_id: Mapped[UUID | None]
    application_id: Mapped[UUID | None]
    amount: Mapped[int] = mapped_column(BigInteger)
    lines: Mapped[dict[str, Any]]  # {"dues": [[charge, amount], ...]}
    status: Mapped[str] = mapped_column(default="started")
    order_id: Mapped[str]
    started_at: Mapped[datetime]
    tried: Mapped[bool] = mapped_column(default=False, server_default="false")  # no result yet
    checks: Mapped[int] = mapped_column(default=0, server_default="0")
    next_check_at: Mapped[datetime | None]
    expires_at: Mapped[datetime]


class ProviderMessage(Identified, Tenant, Base):
    """Only messages that were proved genuine. Numbers only, and no details of the payer."""

    __tablename__ = "provider_messages"
    __table_args__ = (
        UniqueConstraint(
            "organization_id", "account_id", "event_id", name="uq_provider_messages_event"
        ),
        tenant_fk("account_id", "payment_accounts"),
    )
    account_id: Mapped[UUID]
    event_id: Mapped[str]
    kind: Mapped[str]
    order_id: Mapped[str | None]
    number: Mapped[str | None]  # of the payment, refund or dispute that the message is about
    received_at: Mapped[datetime] = mapped_column(server_default=func.now())
    done_at: Mapped[datetime | None]


class OnlinePayment(Identified, Tenant, Base):
    """Rows are only added, together with the entry and the receipt."""

    __tablename__ = "online_payments"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        # Not only within one account: the same provider account can be connected twice.
        UniqueConstraint(
            "organization_id", "provider_payment_id", name="uq_online_payments_provider"
        ),
        UniqueConstraint("organization_id", "entry_id", name="uq_online_payments_entry"),
        Index("ix_online_payments_attempt", "organization_id", "attempt_id"),
        UniqueConstraint("organization_id", "applicant_money_id", name="uq_online_payments_money"),
        tenant_fk("application_id", "applications"),
        tenant_fk("applicant_money_id", "applicant_money"),
        CheckConstraint(
            "(application_id IS NULL) = (applicant_money_id IS NULL)", name="applicant"
        ),
        CheckConstraint(
            "(student_id IS NULL) = (entry_id IS NULL)"
            " AND (application_id IS NOT NULL OR entry_id IS NOT NULL)",
            name="entry",
        ),
        linked(
            ["account_id", "attempt_id"],
            "payment_attempts",
            ["account_id", "id"],
            "fk_online_payments_attempt",
        ),
        linked(
            ["school_id", "student_id", "entry_id"],
            "fee_entries",
            ["school_id", "student_id", "id"],
            "fk_online_payments_entry",
        ),
        CheckConstraint("amount > 0", name="amount"),
        CheckConstraint("way IN ('upi','card','net_banking','wallet','other')", name="way"),
    )
    attempt_id: Mapped[UUID]
    account_id: Mapped[UUID]
    school_id: Mapped[UUID]
    student_id: Mapped[UUID | None]  # these two are set once, at admission, for an applicant
    provider_payment_id: Mapped[str]
    entry_id: Mapped[UUID | None]
    application_id: Mapped[UUID | None]
    applicant_money_id: Mapped[UUID | None]
    amount: Mapped[int] = mapped_column(BigInteger)
    way: Mapped[str]
    paid_at: Mapped[datetime]
    confirmed_at: Mapped[datetime]


class OnlineRefund(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "online_refunds"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "entry_id", name="uq_online_refunds_entry"),
        UniqueConstraint(
            "organization_id", "provider_refund_id", name="uq_online_refunds_provider"
        ),
        Index("ix_online_refunds_payment", "organization_id", "online_payment_id"),
        tenant_fk("online_payment_id", "online_payments"),
        tenant_fk("request_id", "fee_requests"),
        tenant_fk("entry_id", "fee_entries"),
        CheckConstraint("amount > 0", name="amount"),
        CheckConstraint("kind IN ('refund','chargeback')", name="kind"),
        CheckConstraint("status IN ('sending','sent','done','refused')", name="status"),
        UniqueConstraint(
            "organization_id", "applicant_refund_id", name="uq_online_refunds_applicant"
        ),
        tenant_fk("applicant_refund_id", "applicant_refunds"),
        CheckConstraint(
            "kind = 'chargeback' OR request_id IS NOT NULL OR applicant_refund_id IS NOT NULL",
            name="request",
        ),
        CheckConstraint("(entry_id IS NULL) = (applicant_refund_id IS NOT NULL)", name="entry"),
    )
    online_payment_id: Mapped[UUID]
    request_id: Mapped[UUID | None]
    kind: Mapped[str]
    entry_id: Mapped[UUID | None]
    applicant_refund_id: Mapped[UUID | None]
    amount: Mapped[int] = mapped_column(BigInteger)
    status: Mapped[str]
    provider_refund_id: Mapped[str | None]  # or the number of the dispute
    checks: Mapped[int] = mapped_column(default=0, server_default="0")
    sent_at: Mapped[datetime | None]
    done_at: Mapped[datetime | None]


class Settlement(Identified, Tenant, Timestamps, Base):
    """A transfer from the provider to the school's bank."""

    __tablename__ = "settlements"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint(
            "organization_id",
            "account_id",
            "provider_settlement_id",
            name="uq_settlements_provider",
        ),
        Index("ix_settlements_school", "organization_id", "school_id", "settled_on"),
        account_of_school("fk_settlements_account"),
    )
    account_id: Mapped[UUID]
    school_id: Mapped[UUID]
    provider_settlement_id: Mapped[str]
    bank_reference: Mapped[str | None]
    settled_on: Mapped[date]
    payments: Mapped[int] = mapped_column(BigInteger)
    refunds: Mapped[int] = mapped_column(BigInteger)
    charges: Mapped[int] = mapped_column(BigInteger)
    tax: Mapped[int] = mapped_column(BigInteger)
    amount: Mapped[int] = mapped_column(BigInteger)


class SettlementLine(Identified, Tenant, Base):
    __tablename__ = "settlement_lines"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "settlement_id",
            "kind",
            "provider_number",
            name="uq_settlement_lines_number",
        ),
        Index("ix_settlement_lines_payment", "organization_id", "online_payment_id"),
        tenant_fk("settlement_id", "settlements"),
        tenant_fk("online_payment_id", "online_payments"),
        tenant_fk("online_refund_id", "online_refunds"),
        CheckConstraint("kind IN ('payment','refund','other')", name="kind"),
    )
    settlement_id: Mapped[UUID]
    kind: Mapped[str]
    provider_number: Mapped[str]
    amount: Mapped[int] = mapped_column(BigInteger)
    charge: Mapped[int] = mapped_column(BigInteger)
    tax: Mapped[int] = mapped_column(BigInteger)
    online_payment_id: Mapped[UUID | None]
    online_refund_id: Mapped[UUID | None]


class PaymentProblem(Identified, Tenant, Versioned, Timestamps, Base):
    """A difference that a person must look at. Closing it changes no money."""

    __tablename__ = "payment_problems"
    __table_args__ = (
        Index(
            "uq_payment_problems_open",
            "organization_id",
            "account_id",
            "kind",
            "provider_number",
            unique=True,
            postgresql_where=text("status = 'open'"),
        ),
        Index("ix_payment_problems_school", "organization_id", "school_id", "status"),
        account_of_school("fk_payment_problems_account"),
        tenant_fk("attempt_id", "payment_attempts"),
        tenant_fk("done_by", "users"),
        CheckConstraint(
            "kind IN ('not_in_accounts','not_settled','other_amount','unknown_line',"
            "'chargeback','refund_refused')",
            name="kind",
        ),
        CheckConstraint("status IN ('open','done')", name="status"),
        CheckConstraint(
            "status = 'open' OR (note IS NOT NULL AND done_by IS NOT NULL)", name="done"
        ),
    )
    account_id: Mapped[UUID]
    school_id: Mapped[UUID]
    kind: Mapped[str]
    attempt_id: Mapped[UUID | None]
    provider_number: Mapped[str]
    amount: Mapped[int | None] = mapped_column(BigInteger)
    found_at: Mapped[datetime]
    status: Mapped[str] = mapped_column(default="open")
    note: Mapped[str | None]
    done_by: Mapped[UUID | None]
    done_at: Mapped[datetime | None]


ADD_ONLY = ("online_payments",)
TABLES = (
    "payment_accounts",
    "payment_settings",
    "payment_attempts",
    "provider_messages",
    "online_refunds",
    "settlements",
    "settlement_lines",
    "payment_problems",
    *ADD_ONLY,
)
