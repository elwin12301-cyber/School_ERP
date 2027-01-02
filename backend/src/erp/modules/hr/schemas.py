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
