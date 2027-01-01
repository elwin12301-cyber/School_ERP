"""Request and response types of contracts/openapi.yaml."""

from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from erp.core.schemas import Input, Name, Output, Reason

Version = Annotated[int, Field(ge=1)]
Clock = Annotated[str, StringConstraints(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")]
Month = Annotated[str, StringConstraints(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")]


def distinct[T](values: list[T]) -> list[T]:
    if len(set(values)) != len(values):
        raise ValueError("listed twice")
    return values


def given(body: BaseModel, *may_be_empty: str) -> dict[str, Any]:
    """The values sent, without the version. A null counts as "not sent" unless it may be empty."""
    values = body.model_dump(exclude_unset=True, exclude={"version", "reason"})
    return {k: v for k, v in values.items() if v is not None or k in may_be_empty}


class AttendanceSettings(Output):
    school_id: UUID
    edit_days: int
    low_percentage: int | None
    version: int


class AttendanceSettingsUpdate(Input):
    version: Annotated[int, Field(ge=0)]
    edit_days: Annotated[int, Field(ge=0, le=7)] | None = None
    low_percentage: Annotated[int, Field(ge=1, le=100)] | None = None


class WeeklyOff(Input):
    weekday: Annotated[int, Field(ge=1, le=7)]
    weeks: Annotated[list[Annotated[int, Field(ge=1, le=5)]], AfterValidator(distinct)]


class CalendarDay(Output):
    id: UUID
    kind: Literal["holiday", "working_day"]
    name: str
    starts_on: date
    ends_on: date
    campus_id: UUID | None
    class_ids: list[UUID]
    version: int


class SchoolDays(Output):
    year_id: UUID
    weekly_off: list[WeeklyOff]
    days: list[CalendarDay]
    version: int


class WeeklyOffUpdate(Input):
    version: Annotated[int, Field(ge=0)]
    weekly_off: Annotated[list[WeeklyOff], Field(max_length=7)]
    affected_registers: Annotated[int, Field(ge=0)] = 0


class CalendarDayCreate(Input):
    kind: Literal["holiday", "working_day"]
    name: Name
    starts_on: date
    ends_on: date
    campus_id: UUID | None = None
    class_ids: Annotated[list[UUID], AfterValidator(distinct)] | None = None
    affected_registers: Annotated[int, Field(ge=0)] = 0


class CalendarDayUpdate(Input):
    version: Version
    name: Name | None = None
    starts_on: date | None = None
    ends_on: date | None = None
    campus_id: UUID | None = None
    class_ids: Annotated[list[UUID], AfterValidator(distinct)] | None = None
    affected_registers: Annotated[int, Field(ge=0)] = 0


class Counts(Output):
    present: int
    absent: int
    late: int
    half_day: int
    leave: int
    not_marked: int


class SectionDay(Output):
    section_id: UUID
    class_name: str
    section_name: str | None
    day: Literal["school_day", "weekly_off", "holiday", "outside_year"]
    marked: bool
    marked_by: str | None
    marked_at: datetime | None
    counts: Counts
    class_teacher: str | None


class CampusDay(Output):
    campus_id: UUID
    on: date
    sections: list[SectionDay]


class Contact(Output):
    full_name: str
    relationship: str
    phone: str | None


class ContactResult(Output):
    result: Literal["reached", "not_reached", "wrong_number"]
    kind: Literal["illness", "family", "travel", "religious", "other"] | None
    note: str | None
    by: str
    at: datetime


class Absence(Output):
    student_id: UUID
    full_name: str
    section_id: UUID
    class_name: str
    section_name: str | None
    roll_number: int | None
    main_contact: Contact | None
    last_result: ContactResult | None


class Mark(Output):
    student_id: UUID
    full_name: str
    roll_number: int | None
    photo: str | None
    status: Literal["present", "absent", "late", "half_day", "leave"] | None
    proposed: Literal["present", "absent", "late", "half_day", "leave"]
    arrived_at: Clock | None
    corrected: bool


class Register(Output):
    section_id: UUID
    on: date
    day: Literal["school_day", "weekly_off", "holiday", "outside_year"]
    day_name: str | None
    marked: bool
    marked_by: str | None
    marked_at: datetime | None
    marked_later: bool
    students: list[Mark]
    can: Literal["nothing", "mark", "correct"]
    needs_reason: bool
    version: int


class MarkInput(Input):
    student_id: UUID
    status: Literal["present", "absent", "late", "half_day", "leave"]
    arrived_at: Clock | None = None


class RegisterSave(Input):
    version: Annotated[int, Field(ge=0)]
    marks: Annotated[list[MarkInput], Field(min_length=1, max_length=500)]
    reason: Reason | None = None


class MarkChange(Output):
    student_id: UUID
    full_name: str
    before: Literal["present", "absent", "late", "half_day", "leave"] | None
    after: Literal["present", "absent", "late", "half_day", "leave"]
    reason: str | None
    by: str
    at: datetime


class MonthDay(Output):
    on: date
    day: Literal["school_day", "weekly_off", "holiday", "outside_year"]
    marked: bool


class MonthRow(Output):
    student_id: UUID
    full_name: str
    roll_number: int | None
    marks: list[Literal["present", "absent", "late", "half_day", "leave"] | None]
    attended: float
    held: int
    percentage: float | None


class MonthRegister(Output):
    section_id: UUID
    month: str
    days: list[MonthDay]
    students: list[MonthRow]


class StudentDay(Output):
    on: date
    status: Literal["present", "absent", "late", "half_day", "leave"]
    arrived_at: Clock | None
    counts: bool


class StudentAttendance(Output):
    student_id: UUID
    year_id: UUID
    attended: float
    held: int
    percentage: float | None
    days: list[StudentDay]


class LowStudent(Output):
    student_id: UUID
    full_name: str
    section_id: UUID
    class_name: str
    section_name: str | None
    attended: float
    held: int
    percentage: float


class LowAttendance(Output):
    limit: int | None
    students: list[LowStudent]


class Leave(Output):
    id: UUID
    student_id: UUID
    first_day: date
    last_day: date
    kind: Literal["illness", "family", "travel", "religious", "other"]
    asked_by: str
    note: str | None
    status: Literal["active", "cancelled"]
    recorded_by: str
    recorded_at: datetime
    version: int


class LeaveCreate(Input):
    first_day: date
    last_day: date
    kind: Literal["illness", "family", "travel", "religious", "other"]
    asked_by: Name
    note: Reason | None = None
    reason: Reason | None = None


class LeaveUpdate(Input):
    version: Version
    first_day: date | None = None
    last_day: date | None = None
    kind: Literal["illness", "family", "travel", "religious", "other"] | None = None
    asked_by: Name | None = None
    note: Reason | None = None
    reason: Reason | None = None


class LeaveCancel(Input):
    version: Version
    reason: Reason | None = None


class ContactCreate(Input):
    student_id: UUID
    result: Literal["reached", "not_reached", "wrong_number"]
    kind: Literal["illness", "family", "travel", "religious", "other"] | None = None
    note: Reason | None = None


class OwnSection(Output):
    section_id: UUID
    class_name: str
    section_name: str | None
    day: Literal["school_day", "weekly_off", "holiday", "outside_year"]
    marked: bool


class LeaveRequest(Output):
    id: UUID
    student_id: UUID
    full_name: str
    class_name: str
    section_name: str | None
    first_day: date
    last_day: date
    kind: Literal["illness", "family", "travel", "religious", "other"]
    note: str | None
    asked_by: str
    asked_at: datetime
    status: Literal["waiting", "accepted", "refused", "withdrawn"]
    decided_by: str | None
    answer: str | None
    may_decide: bool
    version: int


class LeaveRequestPage(Output):
    items: list[LeaveRequest]
    next_cursor: str | None


class LeaveDecision(Input):
    version: Version
    accept: bool
    answer: Reason | None = None  # required to refuse
    reason: Reason | None = None  # required if old absences change
