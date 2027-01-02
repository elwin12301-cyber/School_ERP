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
