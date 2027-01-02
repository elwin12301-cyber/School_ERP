"""Request and response shapes. See specs/009-staff-hr/contracts/openapi.yaml."""

from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from erp.core.schemas import Input, Output

Version = Annotated[int, Field(ge=0)]
Prefix = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10)]
DayBasis = Literal["month", "thirty", "twenty_six"]


def _week(days: list[int]) -> list[int]:
    if len(set(days)) != len(days) or len(days) > 6:
        raise ValueError("days of the week")
    return sorted(days)


# Days of the week that are off, Monday being 1. Not all seven can be.
Offs = Annotated[list[Annotated[int, Field(ge=1, le=7)]], AfterValidator(_week)]


def given(body: BaseModel) -> dict[str, Any]:
    """The values sent, without the version. A null counts as "not sent"."""
    values = body.model_dump(exclude_unset=True, exclude={"version"})
    return {k: v for k, v in values.items() if v is not None}


class Settings(Output):
    school_id: UUID
    enabled: bool
    leave_year_month: int
    number_prefix: str
    next_number: int
    teaching_offs: list[int]
    other_offs: list[int]
    day_basis: DayBasis
    version: int


class SettingsSave(Input):
    version: Version
    enabled: bool | None = None
    leave_year_month: Annotated[int, Field(ge=1, le=12)] | None = None
    number_prefix: Prefix | None = None
    next_number: Annotated[int, Field(ge=1, le=1_000_000)] | None = None
    teaching_offs: Offs | None = None
    other_offs: Offs | None = None
    day_basis: DayBasis | None = None


Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Long = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+?[0-9 \-]{6,20}$")]
Email = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=200, pattern=r"^[^@\s]+@[^@\s]+$")
]
Gender = Literal["female", "male", "other", "not_stated"]
Employment = Literal["permanent", "probation", "contract", "part_time"]
DocumentKind = Literal[
    "appointment_letter",
    "identity_proof",
    "address_proof",
    "qualification",
    "experience",
    "police_check",
    "photograph",
    "other",
]


class Staff(Output):
    id: UUID
    school_id: UUID
    campus_id: UUID
    user_id: UUID | None
    employee_number: str
    full_name: str
    born_on: date
    gender: Gender
    phone: str
    email: str | None
    address: str | None
    emergency_name: str | None
    emergency_phone: str | None
    teaching: bool
    designation: str
    department: str | None
    employment_type: Employment
    joined_on: date
    qualifications: str | None
    earlier_work: str | None
    weekly_offs: list[int] | None
    left_on: date | None
    leaving_reason: str | None
    version: int


class StaffPage(Output):
    items: list[Staff]
    next_cursor: str | None


class StaffCreate(Input):
    campus_id: UUID
    user_id: UUID | None = None
    full_name: Short | None = None
    born_on: date
    gender: Gender
    phone: Phone
    email: Email | None = None
    address: Long | None = None
    emergency_name: Short | None = None
    emergency_phone: Phone | None = None
    teaching: bool
    designation: Short
    department: Short | None = None
    employment_type: Employment
    joined_on: date
    qualifications: Long | None = None
    earlier_work: Long | None = None
    confirm_duplicate: bool = False


class StaffUpdate(Input):
    version: Version
    campus_id: UUID | None = None
    user_id: UUID | None = None
    full_name: Short | None = None
    born_on: date | None = None
    gender: Gender | None = None
    phone: Phone | None = None
    email: Email | None = None
    address: Long | None = None
    emergency_name: Short | None = None
    emergency_phone: Phone | None = None
    teaching: bool | None = None
    designation: Short | None = None
    department: Short | None = None
    employment_type: Employment | None = None
    joined_on: date | None = None
    qualifications: Long | None = None
    earlier_work: Long | None = None
    weekly_offs: Offs | None = None


class Account(Output):
    user_id: UUID
    full_name: str
    username: str


class Accounts(Output):
    items: list[Account]


class Correction(Output):
    id: UUID
    staff_id: UUID
    full_name: str
    text: str
    asked_at: datetime
    accepted: bool | None
    note: str | None


class Corrections(Output):
    items: list[Correction]


class CorrectionAsk(Input):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1000)]


class CorrectionAnswer(Input):
    accept: bool
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None


class MyRecord(Output):
    staff: Staff
    corrections: list[Correction]


class Document(Output):
    id: UUID
    kind: DocumentKind
    media_type: str
    size: int
    expires_on: date | None
    added_at: datetime


class Documents(Output):
    items: list[Document]


PerYear = Annotated[int, Field(ge=0, le=366)]
LeaveStatus = Literal["waiting", "approved", "refused", "withdrawn", "cancelled"]
Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]


class LeaveType(Output):
    id: UUID
    name: str
    days_per_year: int
    carry_over: int
    half_days: bool
    paid: bool
    active: bool
    version: int


class LeaveTypes(Output):
    items: list[LeaveType]


class LeaveTypeSave(Input):
    id: UUID | None = None
    version: Version
    name: Short
    days_per_year: PerYear
    carry_over: PerYear
    half_days: bool
    paid: bool
    active: bool


class Balance(Output):
    """Days are in hundredths."""

    type_id: UUID
    name: str
    leave_year: int
    granted: int
    taken: int
    remaining: int


class Balances(Output):
    items: list[Balance]


class BalanceAdjust(Input):
    type_id: UUID
    days: Annotated[int, Field(ge=-36_600, le=36_600, multiple_of=50)]
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class Leave(Output):
    id: UUID
    staff_id: UUID
    full_name: str
    type_id: UUID
    type_name: str
    first_day: date
    last_day: date
    half: bool
    days: int
    unpaid_days: int
    reason: str | None
    status: LeaveStatus
    note: str | None
    classes: list[str]
    version: int


class LeavePage(Output):
    items: list[Leave]
    next_cursor: str | None


class LeaveAsk(Input):
    type_id: UUID
    first_day: date
    last_day: date
    half: bool = False
    reason: Note | None = None


class LeaveCount(Output):
    days: int
    unpaid_days: int
    remaining: int


class LeaveDecide(Input):
    version: Version
    decision: Literal["approve", "refuse", "cancel"]
    note: Note | None = None


class VersionOnly(Input):
    version: Version


DayState = Literal["present", "absent", "half", "late"]


class DayLine(Output):
    staff_id: UUID
    full_name: str
    designation: str
    status: DayState | None
    on_leave: bool
    day_off: bool
    version: int


class DayList(Output):
    on: date
    closed: bool
    items: list[DayLine]


class DayEntry(Input):
    staff_id: UUID
    status: DayState
    version: Version


class DaySave(Input):
    entries: Annotated[list[DayEntry], Field(min_length=1, max_length=500)]
    reason: Note | None = None


class MonthLine(Output):
    """Leave and unpaid days are in hundredths, the others are counts of days."""

    staff_id: UUID
    full_name: str
    present: int
    absent: int
    half: int
    late: int
    leave: int
    unpaid: int
    missing: int


class Month(Output):
    month: str
    closed: bool
    items: list[MonthLine]


class MonthClose(Input):
    confirm_missing: bool = False


class DayChange(Output):
    id: UUID
    staff_id: UUID
    full_name: str
    on: date
    old: DayState | None
    new: DayState
    reason: str
    approved: bool | None


class DayChanges(Output):
    items: list[DayChange]


class DayChangeAsk(Input):
    on: date
    status: DayState
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class Approval(Input):
    approve: bool
    note: Note | None = None


Money = Annotated[int, Field(ge=0, le=100_000_000_00)]
PartKind = Literal["earning", "deduction"]
RateKind = Literal["fund", "insurance", "professional_tax"]
MonthName = Annotated[str, StringConstraints(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]
Method = Literal["bank_transfer", "cheque", "cash"]
Number = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=30, pattern=r"^[A-Za-z0-9 /\-]*$")
]


class Part(Output):
    id: UUID
    name: str
    kind: PartKind
    wage: bool
    active: bool
    version: int


class Parts(Output):
    items: list[Part]


class PartSave(Input):
    id: UUID | None = None
    version: Version
    name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60, pattern=r"^[^@]")
    ]
    kind: PartKind
    wage: bool
    active: bool


class Slab(Input):
    from_amount: Money
    amount: Money


class RateValues(Input):
    """Rates are in hundredths of a percent."""

    employee_rate: Annotated[int, Field(ge=0, le=10_000)] | None = None
    employer_rate: Annotated[int, Field(ge=0, le=10_000)] | None = None
    limit: Money | None = None
    rounding: Literal["nearest", "up"] = "nearest"
    slabs: Annotated[list[Slab], Field(max_length=20)] | None = None


class RateSet(Output):
    id: UUID
    kind: RateKind
    from_day: date
    values: RateValues
    confirmed_by: str
    at: datetime


class RateSets(Output):
    items: list[RateSet]


class RateSave(Input):
    kind: RateKind
    from_day: date
    values: RateValues


class Amount(Input):
    part_id: UUID
    amount: Money


class Salary(Output):
    from_day: date
    lines: list[Amount]
    by: str
    at: datetime


class Salaries(Output):
    items: list[Salary]


class SalarySave(Input):
    from_day: date
    lines: Annotated[list[Amount], Field(min_length=1, max_length=30)]


class Private(Output):
    pan: str | None
    bank_account: str | None
    bank_code: str | None
    fund_number: str | None
    insurance_number: str | None
    version: int


class PrivateSave(Input):
    version: Version
    pan: Number | None = None
    bank_account: Number | None = None
    bank_code: Number | None = None
    fund_number: Number | None = None
    insurance_number: Number | None = None


class Advance(Output):
    id: UUID
    amount: int
    monthly: int
    given_on: date
    reason: str
    recovered: int
    closed: bool
    version: int


class Advances(Output):
    items: list[Advance]


class AdvanceSave(Input):
    amount: Annotated[int, Field(ge=100, le=100_000_000_00)]
    monthly: Annotated[int, Field(ge=100, le=100_000_000_00)]
    given_on: date
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class AdvanceUpdate(Input):
    version: Version
    monthly: Annotated[int, Field(ge=100, le=100_000_000_00)] | None = None
    closed: bool | None = None
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class PayMonth(Output):
    id: UUID
    month: str
    status: Literal["draft", "approved", "paid"]
    prepared_by: str
    approved_by: str | None
    paid_on: date | None
    method: str | None
    reference: str | None
    gross: int
    net: int
    version: int


class PayMonths(Output):
    items: list[PayMonth]


class SlipLine(Output):
    name: str
    kind: Literal["earning", "deduction", "employer"]
    amount: int
    basis: str | None


class Slip(Output):
    id: UUID
    staff_id: UUID
    full_name: str
    employee_number: str
    month: str
    days_paid: int
    days_unpaid: int
    lines: list[SlipLine]
    gross: int
    deductions: int
    net: int


class PayMonthDetail(Output):
    month: PayMonth
    slips: list[Slip]
    skipped: list[str]


class Prepare(Input):
    month: MonthName


class InputSave(Input):
    income_tax: Money | None = None
    adjustment: Annotated[int, Field(ge=-100_000_000_00, le=100_000_000_00)] | None = None
    adjustment_reason: Note | None = None
    advance_amount: Money | None = None


class Paid(Input):
    version: Version
    paid_on: date
    method: Method
    reference: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None = (
        None
    )


class PayPerson(Output):
    staff_id: UUID
    full_name: str
    employee_number: str
    designation: str
    has_salary: bool


class PayStaff(Output):
    items: list[PayPerson]


class SlipSummary(Output):
    id: UUID
    month: str
    net: int


class SlipList(Output):
    items: list[SlipSummary]


class Leaving(Output):
    classes: list[str]
    leave_remaining: int  # hundredths of a day
    advance_owed: int | None  # only for those who may see salaries
    hand_back: str | None


class LeavingSave(Input):
    version: Version
    left_on: date | None = None  # none: the person stays after all
    reason: Note | None = None
    hand_back: Note | None = None


LetterKind = Literal["experience", "relieving"]


class LetterMake(Input):
    kind: LetterKind


class Letter(Output):
    id: UUID
    kind: LetterKind
    number: str
    at: datetime


class Letters(Output):
    items: list[Letter]


class Count(Output):
    name: str
    count: int


class Expiring(Output):
    staff_id: UUID
    full_name: str
    kind: str
    expires_on: date


class Report(Output):
    by_type: list[Count]
    by_campus: list[Count]
    expiring: list[Expiring]  # empty for those who may not see documents
