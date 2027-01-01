"""Request and response types of contracts/openapi.yaml."""

from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from erp.core.schemas import Input, Name, Output, Reason

Version = Annotated[int, Field(ge=1)]
Paise = Annotated[int, Field(ge=1, le=10_000_000_000)]  # up to ten crore rupees


def distinct[T](values: list[T]) -> list[T]:
    if len(set(values)) != len(values):
        raise ValueError("listed twice")
    return values


def given(body: BaseModel, *may_be_empty: str) -> dict[str, Any]:
    """The values sent, without the version. A null counts as "not sent" unless it may be empty."""
    values = body.model_dump(exclude_unset=True, exclude={"version", "reason"})
    return {k: v for k, v in values.items() if v is not None or k in may_be_empty}


class LateRule(Input):
    days_of_grace: Annotated[int, Field(ge=0, le=90)]
    per: Literal["once", "day"]
    amount: Paise
    maximum: Version | None


class FeeSettingsOut(Output):
    school_id: UUID
    receipt_prefix: str
    next_receipt: str
    cheque_return_charge: int | None
    late_rule: LateRule | None
    version: int


class FeeSettingsUpdate(Input):
    version: Annotated[int, Field(ge=0)]
    receipt_prefix: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=0, max_length=20)] | None
    ) = None
    cheque_return_charge: Version | None = None
    late_rule: LateRule | None = None


class FeeHeadOut(Output):
    id: UUID
    school_id: UUID
    name: str
    applies_to: Literal["everyone", "new_students", "optional"]
    status: Literal["active", "inactive"]
    version: int


class FeeHeadCreate(Input):
    name: Name
    applies_to: Literal["everyone", "new_students", "optional"]


class FeeHeadUpdate(Input):
    version: Version
    name: Name | None = None
    status: Literal["active", "inactive"] | None = None


class Instalment(Output):
    id: UUID
    name: str
    due_on: date


class InstalmentInput(Input):
    name: Name
    due_on: date
    id: UUID | None = None


class PlanAmount(Input):
    fee_head_id: UUID
    instalment_id: UUID
    amount: Paise


class ClassPlan(Output):
    class_id: UUID
    class_name: str
    amounts: list[PlanAmount]
    total: int
    charged_students: int


class FeePlanOut(Output):
    year_id: UUID
    instalments: list[Instalment]
    classes: list[ClassPlan]
    version: int


class InstalmentsUpdate(Input):
    version: Annotated[int, Field(ge=0)]
    instalments: Annotated[list[InstalmentInput], Field(min_length=1, max_length=24)]


class ClassPlanUpdate(Input):
    version: Version
    amounts: Annotated[list[PlanAmount], Field(max_length=500)]


class PlanCopy(Input):
    to_year_id: UUID
    increase_percent: Annotated[float, Field(ge=-50, le=100)]
    round_to: Version
    preview: bool = False


class ApplyPlan(Input):
    year_id: UUID
    class_id: UUID
    student_ids: Annotated[list[UUID], Field(max_length=500), AfterValidator(distinct)] | None = (
        None
    )
    instalment_ids: Annotated[list[UUID], AfterValidator(distinct)] | None = None
    preview: bool = False


class ApplyResult(Output):
    saved: bool
    students: int
    charges: int
    total: int
    already_charged: int


class Mismatch(Output):
    student_id: UUID
    full_name: str
    class_name: str
    kind: Literal["not_charged", "other_class", "optional_changed", "plan_changed"]
    charged: int
    planned: int


class OptionalFee(Output):
    fee_head_id: UUID
    name: str
    chosen: bool


class OptionalFeesUpdate(Input):
    year_id: UUID
    fee_head_ids: Annotated[list[UUID], AfterValidator(distinct)]


class SingleCharge(Input):
    fee_head_id: UUID
    year_id: UUID
    amount: Paise
    due_on: date
    reason: Reason


class Entry(Output):
    id: UUID
    kind: Literal["charge", "concession", "late_fee", "payment", "refund", "reversal"]
    on: date
    amount: int
    balance: int
    fee_head: str | None
    instalment: str | None
    due_on: date | None
    method: Literal["cash", "cheque", "upi", "card_machine", "bank_transfer", "online"] | None
    reference: str | None
    receipt_id: UUID | None
    receipt_number: str | None
    reversed: bool
    cleared: bool | None
    reason: str | None
    by: str
    at: datetime


class Due(Output):
    charge_id: UUID
    fee_head: str
    instalment: str | None
    year_name: str
    due_on: date
    amount: int
    concession: int
    paid: int
    left: int
    overdue: bool
    late_fee: int


class Account(Output):
    student_id: UUID
    school_id: UUID
    year_id: UUID | None
    full_name: str
    class_name: str | None
    section_name: str | None
    admission_number: str
    balance: int
    overdue: int
    advance: int
    dues: list[Due]
    entries: list[Entry]
    optional_fees: list[OptionalFee]
    waiting_requests: int
    can: list[Literal["charge", "collect", "ask"]]


class Allocation(Input):
    charge_id: UUID
    amount: Paise


class StudentPayment(Input):
    student_id: UUID
    amount: Paise
    balance_seen: int
    allocations: Annotated[list[Allocation], Field(max_length=200)] | None = None
    late_fees: Annotated[list[Allocation], Field(max_length=200)] | None = None
    late_fee_left_out: Reason | None = None


class Collect(Input):
    payments: Annotated[list[StudentPayment], Field(min_length=1, max_length=10)]
    method: Literal["cash", "cheque", "upi", "card_machine", "bank_transfer"]
    received_on: date
    reference: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)] | None
    ) = None
    instrument_date: date | None = None
    bank: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)] | None
    ) = None
    payer: Name | None = None


class ReceiptLine(Output):
    fee_head: str
    instalment: str | None
    amount: int


class ReceiptOut(Output):
    id: UUID
    number: str
    school_name: str
    student_id: UUID
    full_name: str
    admission_number: str
    class_name: str | None
    section_name: str | None
    received_on: date
    method: Literal["cash", "cheque", "upi", "card_machine", "bank_transfer", "online"]
    reference: str | None
    payer: str | None
    lines: list[ReceiptLine]
    advance: int
    amount: int
    amount_in_words: str
    balance_after: int
    collected_by: str
    cancelled: bool
    cancel_reason: str | None
    copies: int


class UseAdvance(Input):
    amount: Paise
    allocations: list[Allocation] | None = None


class ChequeResult(Input):
    result: Literal["cleared", "returned"]
    on: date
    charge_return: bool = False
    note: Reason | None = None


class ConcessionKindOut(Output):
    id: UUID
    school_id: UUID
    name: str
    status: Literal["active", "inactive"]
    version: int


class ConcessionKindCreate(Input):
    name: Name


class ConcessionKindUpdate(Input):
    version: Version
    name: Name | None = None
    status: Literal["active", "inactive"] | None = None


class RequestCreate(Input):
    kind: Literal["concession", "reversal", "refund"]
    reason: Reason
    concession_kind_id: UUID | None = None
    charge_ids: Annotated[list[UUID], Field(max_length=200), AfterValidator(distinct)] | None = None
    percent: Annotated[float, Field(ge=0.01, le=100)] | None = None
    amount: Paise | None = None
    later_charges: bool = False
    until: date | None = None
    entry_id: UUID | None = None
    method: Literal["cash", "cheque", "upi", "card_machine", "bank_transfer", "online"] | None = (
        None
    )
    reference: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)] | None
    ) = None


class FeeRequestOut(Output):
    id: UUID
    student_id: UUID
    full_name: str
    class_name: str | None
    kind: Literal["concession", "reversal", "refund"]
    status: Literal["waiting", "approved", "refused", "withdrawn"]
    amount: int
    summary: str
    reason: str
    asked_by: str
    asked_at: datetime
    decided_by: str | None
    decided_at: datetime | None
    decision_note: str | None
    may_decide: bool
    version: int


class RequestPage(Output):
    items: list[FeeRequestOut]
    next_cursor: str | None


class Decision(Input):
    version: Version
    approve: bool
    note: Reason | None = None


class Contact(Output):
    full_name: str
    relationship: str
    phone: str | None


class OverdueStudent(Output):
    student_id: UUID
    full_name: str
    class_name: str | None
    section_name: str | None
    overdue: int
    balance: int
    oldest_due_on: date
    main_contact: Contact | None
    last_note: str | None
    promised_on: date | None


class Overdue(Output):
    on: date
    total: int
    students: list[OverdueStudent]


class FollowUp(Output):
    id: UUID
    result: Literal["reached", "not_reached", "wrong_number"]
    note: str | None
    promised_on: date | None
    by: str
    at: datetime


class FollowUpCreate(Input):
    result: Literal["reached", "not_reached", "wrong_number"]
    note: Reason | None = None
    promised_on: date | None = None


class MethodTotal(Output):
    method: Literal["cash", "cheque", "upi", "card_machine", "bank_transfer"]
    receipts: int
    amount: int


class OwnDay(Output):
    on: date
    closed: bool
    totals: list[MethodTotal]
    cancelled: int
    refunds: int
    expected_cash: int
    counted_cash: int | None
    difference: int | None
    note: str | None


class CloseDay(Input):
    on: date
    counted_cash: Annotated[int, Field(ge=0)]
    expected_cash: int
    note: Reason | None = None


class ReportRow(Output):
    label: str
    receipts: int
    amount: int


class Report(Output):
    from_: date = Field(alias="from")
    to: date
    group: str
    rows: list[ReportRow]
    collected: int
    returned: int
    concessions: int
    late_fees_left_out: int
    net: int
