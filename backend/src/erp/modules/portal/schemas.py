"""Request and response types of contracts/openapi.yaml of feature 007."""

from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import AfterValidator, Field, StringConstraints

from erp.core.schemas import Input, Output, Username

Version = Annotated[int, Field(ge=1)]
Count = Annotated[int, Field(ge=0)]
Digits = Annotated[str, StringConstraints(pattern="^[0-9]{4}$")]
Password = Annotated[str, StringConstraints(min_length=12, max_length=128)]
Remark = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


def distinct[T](values: list[T]) -> list[T]:
    if len(set(values)) != len(values):
        raise ValueError("listed twice")
    return values


class PortalNotice(Output):
    school_id: UUID
    number: int  # 0 until first written
    text: str
    written_at: datetime | None


class PortalNoticeSave(Input):
    number: Count  # the one shown to the person
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=20, max_length=20000)]


class PortalAccess(Output):
    student_id: UUID
    student_name: str
    guardian_id: UUID
    guardian_name: str
    relationship: str
    is_main: bool
    state: Literal["no_access", "waiting", "active", "withdrawn", "ended"]
    fees: bool
    username: str | None
    last_sign_in: datetime | None
    adult: bool  # the student is 18 or older
    phone_missing: bool
    version: int  # 0 until access is first given


class PortalAccessSave(Input):
    version: Count
    fees: bool
    note_seen: bool | None = None  # required if a restricted note exists


class PortalAccessEnd(Input):
    version: Version


class SectionAccessGive(Input):
    fees: bool
    preview: bool = False  # return the result without saving anything


class LeftOut(Output):
    student_id: UUID
    student_name: str
    reason: Literal["already_given", "no_main_contact", "phone_missing", "restricted_note"]


class SectionAccessResult(Output):
    saved: bool
    given: list[PortalAccess]
    left_out: list[LeftOut]


class LettersCreate(Input):
    guardian_ids: Annotated[
        list[UUID], Field(min_length=1, max_length=100), AfterValidator(distinct)
    ]
    school_id: UUID


class Letter(Output):
    guardian_id: UUID
    guardian_name: str
    school_name: str
    address: str  # web address to open
    username: str
    code: str  # shown only in this answer
    children: list[str]  # first names only
    expires_at: datetime


class LetterCheck(Input):
    code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=12, max_length=20)]
    phone_digits: Digits


class LetterFound(Output):
    guardian_name: str
    username: str
    has_password: bool  # the letter replaces a forgotten password


class LetterUse(LetterCheck):
    password: Password
    username: Username | None = None


class SignInState(Output):
    next: str | None


class Child(Output):
    student_id: UUID
    full_name: str
    school_name: str
    class_name: str | None
    section_name: str | None
    photo: bool
    fees: bool
    access_until: date | None


class Family(Output):
    full_name: str
    children: list[Child]
    notices: list[PortalNotice]  # must be shown before anything else


class NoticeReading(Input):
    school_id: UUID
    number: Version


class FamilyResult(Output):
    report_card_id: UUID
    year_name: str
    period_name: str
    issued_at: datetime
    revised: bool


class FamilyPaper(Output):
    exam_name: str
    subject_name: str
    title: str | None
    on: date
    starts_at: str
    ends_at: str
    room: str | None


class ChildOverview(Output):
    child: Child
    today: Literal["present", "absent", "late", "half_day", "leave"] | None  # null if not recorded
    attendance_percent: float | None
    newest_result: FamilyResult | None
    next_paper: FamilyPaper | None
    due: int | None  # null without fee access
    overdue: int | None  # paise
    leave_waiting: int


class FamilyDay(Output):
    on: date
    status: Literal["present", "absent", "late", "half_day", "leave", "not_recorded", "day_off"]


class FamilyAttendance(Output):
    month: str
    days: list[FamilyDay]
    attended: float
    held: int
    percent: float | None


class FamilyCard(Output):
    id: UUID
    revised: bool
    issued_at: datetime
    content: dict[str, Any]


class FamilyLeave(Output):
    id: UUID
    first_day: date
    last_day: date
    kind: Literal["illness", "family", "travel", "religious", "other"]
    note: str | None
    status: Literal["waiting", "accepted", "refused", "withdrawn"]
    answer: str | None
    asked_by_me: bool
    asked_at: datetime


class FamilyLeaveCreate(Input):
    first_day: date
    last_day: date
    kind: Literal["illness", "family", "travel", "religious", "other"]
    note: Remark | None = None


class FamilyDue(Output):
    id: UUID
    name: str
    due_on: date
    amount: int  # paise
    concession: int  # paise
    paid: int  # paise
    open: int  # paise
    overdue: bool
    being_checked: bool  # a payment for it has no answer yet


class FamilyReceiptLine(Output):
    id: UUID
    number: str
    on: date
    amount: int  # paise
    method: str
    cancelled: bool


class FamilyRefund(Output):
    amount: int  # paise
    on: date
    status: Literal["sending", "sent", "done", "refused"]


class FamilyFees(Output):
    dues: list[FamilyDue]
    open: int  # paise
    advance: int  # paise
    receipts: list[FamilyReceiptLine]
    refunds: list[FamilyRefund]
    online: bool  # the school takes online payments now
    lowest_amount: int | None  # null if only full instalments can be paid


class FamilyReceipt(Output):
    id: UUID
    number: str
    cancelled: bool
    content: dict[str, Any]  # as printed, as in the contract of feature 005


class PaymentStart(Input):
    due_ids: Annotated[list[UUID], Field(min_length=1, max_length=50), AfterValidator(distinct)]
    expected: Version  # the total that was shown
    amount: Version | None = None  # for a part payment
    again: bool | None = None  # pay although another payment is being checked


class Checkout(Output):
    provider: Literal["razorpay", "invented"]
    key_id: str
    order_id: str
    return_address: str
    school_name: str


class Payment(Output):
    id: UUID
    student_id: UUID
    amount: int  # paise. 1250050 means ₹12,500.50
    status: Literal["started", "confirmed", "failed", "expired"]
    started_at: datetime
    receipt_id: UUID | None
    checkout: Checkout | None  # only while it can still be paid
