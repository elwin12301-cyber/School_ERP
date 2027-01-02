"""Request and response types of contracts/openapi.yaml of feature 007."""

from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, StringConstraints

from erp.core.schemas import Input, Name, Output, Reason

Version = Annotated[int, Field(ge=1)]
Count = Annotated[int, Field(ge=0)]
Digits = Annotated[str, StringConstraints(pattern="^[0-9]{4}$")]
Secret = Annotated[str, StringConstraints(min_length=1, max_length=200)]
Remark = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


def distinct[T](values: list[T]) -> list[T]:
    if len(set(values)) != len(values):
        raise ValueError("listed twice")
    return values


class PaymentSetup(Output):
    school_id: UUID
    providers: list[Literal["razorpay", "invented"]]  # that this installation offers
    provider: Literal["razorpay", "invented"] | None
    key_ending: str | None
    test: bool | None
    status: Literal["none", "unchecked", "working"]
    checked_at: datetime | None
    message_address: str | None  # to be entered on the provider's page
    last_message_at: datetime | None
    online: bool
    part_payments: bool
    lowest_amount: int | None  # paise
    version: int


class PaymentAccountSave(Input):
    version: Count
    provider: Literal["razorpay", "invented"]
    key_id: Name
    key_secret: Secret
    message_secret: Secret


class PaymentSettingsSave(Input):
    version: Count
    online: bool | None = None
    part_payments: bool | None = None
    lowest_amount: Version | None = None  # paise. 1250050 means ₹12,500.50


class OnlinePayment(Output):
    id: UUID
    attempt_id: UUID
    student_id: UUID | None  # none for the fee of an applicant
    full_name: str
    class_name: str | None
    amount: int  # paise. 1250050 means ₹12,500.50
    status: Literal["started", "confirmed", "failed", "expired"]
    way: Literal["upi", "card", "net_banking", "wallet", "other"] | None
    started_at: datetime
    paid_at: datetime | None
    confirmed_at: datetime | None
    provider_number: str | None
    receipt_id: UUID | None
    receipt_number: str | None
    refunded: int  # paise
    settled_on: date | None


class OnlinePaymentPage(Output):
    items: list[OnlinePayment]
    next_cursor: str | None


class Settlement(Output):
    id: UUID
    on: date
    bank_reference: str | None
    payments: int  # paise
    refunds: int  # paise
    charges: int  # paise
    tax: int  # paise
    amount: int  # paise sent to the bank
    problems: int


class SettlementPage(Output):
    items: list[Settlement]
    next_cursor: str | None


class SettlementLine(Output):
    kind: Literal["payment", "refund", "other"]
    provider_number: str
    amount: int
    charge: int  # paise
    tax: int  # paise
    student_id: UUID | None
    full_name: str | None
    receipt_number: str | None
    matched: bool


class SettlementDetail(Output):
    settlement: Settlement
    lines: list[SettlementLine]


class Problem(Output):
    id: UUID
    kind: Literal[
        "not_in_accounts",
        "not_settled",
        "other_amount",
        "unknown_line",
        "chargeback",
        "refund_refused",
    ]
    student_id: UUID | None
    full_name: str | None
    provider_number: str | None
    amount: int | None  # paise
    found_at: datetime
    status: Literal["open", "done"]
    note: str | None
    done_by: str | None
    version: int


class ProblemPage(Output):
    items: list[Problem]
    next_cursor: str | None


class ProblemClose(Input):
    version: Version
    note: Reason


class PayStart(Input):
    kind: Literal["application", "admission"]
    expected: Annotated[int, Field(ge=1)]  # the fee that was shown


class AttemptCheckout(Output):
    address: str
    fields: dict[str, str]


class Attempt(Output):
    id: UUID
    amount: int  # paise
    status: Literal["started", "confirmed", "failed", "expired"]
    receipt_number: str | None
    checkout: AttemptCheckout | None
