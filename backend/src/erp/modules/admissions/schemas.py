"""Request and response shapes. See specs/008-admissions/contracts/openapi.yaml."""

from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from erp.core.schemas import Input, Name, Output

Count = Annotated[int, Field(ge=0, le=100_000)]
Version = Annotated[int, Field(ge=0)]
Months = Annotated[int, Field(ge=0, le=600)]
Paise = Annotated[int, Field(ge=1, le=100_000_000_00)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Prefix = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
DocumentKind = Literal[
    "birth_certificate",
    "previous_report",
    "transfer_certificate",
    "photograph",
    "address_proof",
    "category_certificate",
    "other",
]
RoundStatus = Literal["draft", "open", "closed"]


def given(body: BaseModel) -> dict[str, Any]:
    """The values sent, without the version. A null counts as "not sent"."""
    values = body.model_dump(exclude_unset=True, exclude={"version"})
    return {k: v for k, v in values.items() if v is not None}


class Settings(Output):
    enabled: bool
    enquiry_form: bool
    offer_days: int
    keep_months: int
    number_prefix: str
    version: int


class SettingsSave(Input):
    version: Version
    enabled: bool | None = None
    enquiry_form: bool | None = None
    offer_days: Annotated[int, Field(ge=1, le=90)] | None = None
    keep_months: Annotated[int, Field(ge=1, le=24)] | None = None
    number_prefix: Prefix | None = None


class Notice(Output):
    number: int
    text: str
    written_at: datetime | None


class NoticeSave(Input):
    number: Version
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=20, max_length=20_000)]


class RoundClass(Output):
    id: UUID
    class_id: UUID
    class_name: str
    seats: int
    reference_date: date | None
    min_age_months: int | None
    max_age_months: int | None
    previous_class: str | None
    documents: list[DocumentKind]
    application_fee: int | None
    application_fee_name: str | None
    application_fee_required: bool
    admission_fee: int | None
    admission_fee_name: str | None
    young: bool
    steps_on: bool
    version: int


class RoundClassSave(Input):
    """The whole of a class of a round. What is left out is not asked for."""

    version: Version
    class_id: UUID
    seats: Count
    young: bool
    reference_date: date | None = None
    min_age_months: Months | None = None
    max_age_months: Months | None = None
    previous_class: Short | None = None
    documents: list[DocumentKind] = Field(default_factory=list, max_length=7)
    application_fee: Paise | None = None
    application_fee_name: Short | None = None
    application_fee_required: bool = False
    admission_fee: Paise | None = None
    admission_fee_name: Short | None = None
    steps_on: bool = False


class Round(Output):
    id: UUID
    school_id: UUID
    campus_id: UUID
    year_id: UUID
    name: str
    opens_on: date
    closes_on: date
    status: RoundStatus
    classes: list[RoundClass]
    version: int


class RoundCreate(Input):
    campus_id: UUID
    year_id: UUID
    name: Name
    opens_on: date
    closes_on: date


class RoundUpdate(Input):
    version: Annotated[int, Field(ge=1)]
    name: Name | None = None
    opens_on: date | None = None
    closes_on: date | None = None
    status: RoundStatus | None = None


Gender = Literal["female", "male", "other"]
Relationship = Literal["mother", "father", "guardian"]
Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
Address = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Why = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
CheckName = Literal["age", "previous_class", "documents"]
Outcome = Literal["met", "not_met", "not_known"]
Source = Literal["family", "office", "state"]
State = Literal[
    "received", "waiting_list", "offered", "accepted", "admitted", "not_selected", "withdrawn"
]
FamilyState = Literal[
    "received",
    "missing",
    "checking",
    "waiting_list",
    "offer",
    "offer_expired",
    "accepted",
    "admitted",
    "not_selected",
    "withdrawn",
]
DecisionKind = Literal["offer", "waiting", "not_selected", "accepted", "declined", "withdrawn"]
FeeKind = Literal["application", "admission"]


class Guardian(Input):
    name: Name
    relationship: Relationship
    phone: Phone
    email: Annotated[str, StringConstraints(strip_whitespace=True, max_length=254)] | None = None
    address: Address | None = None
    occupation: Text | None = None
    is_main: bool = False


class Child(Input):
    """What an application says about a child, whoever enters it."""

    round_class_id: UUID
    full_name: Name
    born_on: date
    gender: Gender
    guardians: list[Guardian] = Field(min_length=1, max_length=4)
    notice_number: Version
    previous_school: Text | None = None
    previous_class: Short | None = None
    address: Address | None = None
    mother_tongue: Short | None = None
    nationality: Short | None = None
    social_category: Short | None = None


class ApplicationSend(Child):
    is_parent: bool  # the sender says they are a parent or legal guardian


class ApplicationCreate(Child):
    source: Literal["office", "state"]
    late_reason: Why | None = None
    enquiry_id: UUID | None = None
    confirm_duplicate: bool = False


class ApplicationUpdate(Input):
    version: Annotated[int, Field(ge=1)]
    full_name: Name | None = None
    born_on: date | None = None
    gender: Gender | None = None
    previous_school: Text | None = None
    previous_class: Short | None = None
    address: Address | None = None
    mother_tongue: Short | None = None
    nationality: Short | None = None
    social_category: Short | None = None
    guardians: list[Guardian] | None = Field(default=None, min_length=1, max_length=4)
    reason: Why | None = None
    checked: bool | None = None
    withdraw: bool | None = None


class Override(Input):
    check: CheckName
    reason: Why


class DocumentRequest(Input):
    kind: DocumentKind
    note: Note | None = None


class Check(Output):
    check: CheckName
    outcome: Outcome
    wanted: str
    found: str
    override_reason: str | None


class Document(Output):
    id: UUID
    kind: DocumentKind
    media_type: str
    size: int
    added_at: datetime
    checked: bool


class Asked(Output):
    id: UUID
    kind: DocumentKind
    note: str | None
    done: bool


class Decision(Output):
    kind: DecisionKind
    last_day: date | None
    reason: str | None
    by: str | None
    at: datetime


class Money(Output):
    id: UUID
    kind: FeeKind
    amount: int
    method: str
    on: date
    receipt_number: str
    refunded: int


class Application(Output):
    id: UUID
    school_id: UUID
    number: str
    round_class_id: UUID
    class_name: str
    full_name: str
    born_on: date
    gender: Gender
    previous_school: str | None
    previous_class: str | None
    address: str | None
    mother_tongue: str | None
    nationality: str | None
    social_category: str | None
    guardians: list[Guardian]
    source: Source
    state: State
    waiting_position: int | None
    checked: bool
    checks: list[Check]
    documents: list[Document]
    requests: list[Asked]
    decisions: list[Decision]
    money: list[Money]
    probable_duplicates: list[UUID]
    student_id: UUID | None
    version: int


class ApplicationLine(Output):
    id: UUID
    number: str
    full_name: str
    class_name: str
    state: State
    missing: int
    checked: bool
    unmet: int
    fee_due: bool
    result: str | None


class ApplicationPage(Output):
    items: list[ApplicationLine]
    next_cursor: str | None


class NewCode(Output):
    code: str


class PublicClass(Output):
    round_class_id: UUID
    class_name: str
    reference_date: date | None
    min_age_months: int | None
    max_age_months: int | None
    previous_class: str | None
    documents: list[DocumentKind]
    application_fee: int | None
    application_fee_name: str | None
    admission_fee: int | None
    admission_fee_name: str | None
    social_category: bool


class PublicRound(Output):
    id: UUID
    name: str
    campus_name: str
    year_name: str
    closes_on: date
    classes: list[PublicClass]


class PublicSchool(Output):
    school_id: UUID
    name: str
    enquiry_form: bool
    notice: Notice
    rounds: list[PublicRound]


class Sent(Output):
    number: str
    code: str


class Open(Input):
    number: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
    code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=12, max_length=20)]


class MyDocument(Output):
    id: UUID
    kind: DocumentKind
    checked: bool


class MyRequest(Output):
    kind: DocumentKind
    note: str | None


class MyStep(Output):
    kind: Literal["test", "interview"]
    on: date
    starts_at: str
    place: str
    bring: str | None


class MyFee(Output):
    kind: FeeKind
    name: str
    amount: int
    paid: int
    receipt_number: str | None


class MyApplication(Output):
    number: str
    full_name: str
    school_name: str
    class_name: str
    state: FamilyState
    documents: list[MyDocument]
    missing: list[DocumentKind]
    requests: list[MyRequest]
    steps: list[MyStep]
    offer_last_day: date | None
    fees: list[MyFee]
    online: bool


class Decide(Input):
    application_ids: list[UUID] = Field(min_length=1, max_length=200)
    kind: Literal["offer", "waiting", "not_selected"]
    reason: Why
    last_day: date | None = None
    over_seats_reason: Why | None = None


class OfferAnswer(Input):
    accept: bool


class WaitingOrder(Input):
    application_ids: list[UUID] = Field(min_length=1, max_length=500)
    reason: Why


class DrawRun(Input):
    reason: Why | None = None


class Draw(Output):
    id: UUID
    participants: list[str]
    reason: str | None
    by: str
    at: datetime


class Seats(Output):
    round_class_id: UUID
    class_name: str
    seats: int
    applications: int
    offered: int
    accepted: int
    admitted: int
    waiting: int
    free: int


class Admit(Input):
    version: Annotated[int, Field(ge=1)]
    joined_on: date
    admission_number: Short | None = None
    section_id: UUID | None = None
    student_id: UUID | None = None
    guardian_matches: dict[int, UUID] = Field(default_factory=dict)
    confirm_duplicate: bool = False


class KnownGuardian(Output):
    position: int
    guardian_id: UUID
    name: str


class KnownStudent(Output):
    id: UUID
    full_name: str
    born_on: date


class AdmitProposal(Output):
    students: list[KnownStudent]
    guardians: list[KnownGuardian]
    admission_number: str


class Admitted(Output):
    student_id: UUID


class TakeFee(Input):
    kind: FeeKind
    expected: Annotated[int, Field(ge=1)]
    method: Literal["cash", "cheque", "upi", "card_machine", "bank_transfer"]
    reference: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None = (
        None
    )


class Receipt(Output):
    id: UUID
    number: str
    content: dict[str, Any]


class RefundAsk(Input):
    amount: Annotated[int, Field(ge=1)]
    method: Literal["cash", "cheque", "upi", "bank_transfer", "online"]
    reason: Why


class Refund(Output):
    id: UUID
    money_id: UUID
    amount: int
    status: Literal["waiting", "approved", "refused", "withdrawn"]
    reason: str
    asked_by: str
    may_decide: bool
    version: int


class RefundDecision(Input):
    version: Annotated[int, Field(ge=1)]
    approve: bool
    note: Why | None = None


class FeeLine(Output):
    application_id: UUID
    number: str
    full_name: str
    class_name: str
    state: State
    money: list[Money]
    application_fee: int | None
    admission_fee: int | None


class FeePage(Output):
    items: list[FeeLine]
    next_cursor: str | None


Time = Annotated[str, StringConstraints(pattern="^([01][0-9]|2[0-3]):[0-5][0-9]$")]
Where = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class StepSave(Input):
    id: UUID | None = None  # none for a new time
    version: Annotated[int, Field(ge=0)]
    kind: Literal["test", "interview"]
    on: date
    starts_at: Time
    place: Where
    bring: Where | None = None
    places: Annotated[int, Field(ge=1)]


class Step(Output):
    id: UUID
    kind: Literal["test", "interview"]
    on: date
    starts_at: str
    place: str
    bring: str | None
    places: int
    given: int
    version: int


class StepPlaces(Input):
    application_ids: list[UUID] = Field(min_length=1, max_length=200)


class Result(Output):
    application_id: UUID
    number: str
    full_name: str
    marks: int | None
    remark: str | None
    absent: bool
    version: int


class ResultSave(Input):
    version: Annotated[int, Field(ge=0)]
    marks: Annotated[int, Field(ge=0, le=100000)] | None = None  # hundredths: 4550 means 45.50
    remark: Why | None = None
    absent: bool
    reason: Why | None = None


EnquirySource = Literal["phone", "visit", "website", "referral", "advertisement", "other"]
Contact = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class PublicEnquiry(Input):
    contact_name: Contact
    phone: Contact
    child_name: Contact | None = None
    class_id: UUID | None = None
    notice_number: Annotated[int, Field(ge=1)]


class EnquiryCreate(Input):
    contact_name: Contact
    phone: Contact
    child_name: Contact | None = None
    class_id: UUID | None = None
    source: EnquirySource
    notes: Why | None = None
    responsible_id: UUID | None = None
    next_on: date | None = None


class EnquiryUpdate(Input):
    version: Annotated[int, Field(ge=1)]
    next_on: date | None = None
    notes: Why | None = None
    responsible_id: UUID | None = None
    status: Literal["open", "closed"] | None = None
    reason: Why | None = None


class EnquiryOut(Output):
    id: UUID
    contact_name: str
    phone: str
    child_name: str | None
    class_id: UUID | None
    source: EnquirySource
    notes: str | None
    responsible_id: UUID | None
    responsible_name: str | None
    next_on: date | None
    status: Literal["open", "applied", "closed"]
    reason: str | None
    application_id: UUID | None
    version: int


class EnquiryPage(Output):
    items: list[EnquiryOut]
    next_cursor: str | None


class SourceFigures(Output):
    source: EnquirySource
    enquiries: int
    applications: int
    admitted: int


class Report(Output):
    classes: list[Seats]
    sources: list[SourceFigures]
