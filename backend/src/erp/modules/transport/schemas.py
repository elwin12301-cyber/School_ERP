"""Request and response shapes. See specs/011-transport/contracts/openapi.yaml."""

from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, StringConstraints

from erp.core.schemas import Input, Output, Reason

Version = Annotated[int, Field(ge=0)]
Clock = Annotated[str, StringConstraints(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Code = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
Money = Annotated[int, Field(ge=0, le=100_000_000)]
Check = Literal["gps", "camera", "speed_governor", "attendant"]
Direction = Literal["morning", "afternoon"]
Kind = Literal["driver", "attendant"]
MarkKind = Literal["boarded", "not_boarded", "handed_over"]
EventKind = Literal["breakdown", "accident", "safety", "other"]
Work = Literal["service", "repair"]
Status = Literal["active", "inactive"]


class TransportSettings(Output):
    enabled: bool
    fee_head_id: UUID | None
    one_way_percent: int
    warning_days: int
    provider: str | None
    providers: list[str]
    key_id: str | None
    version: int


class TransportSettingsSave(Input):
    enabled: bool
    fee_head_id: UUID | None = None
    one_way_percent: Annotated[int, Field(ge=1, le=100)]
    warning_days: Annotated[int, Field(ge=1, le=180)]
    provider: Code | None = None
    key_id: Code | None = None
    secret: Code | None = None
    version: Version


class VehicleWrite(Input):
    campus_id: UUID
    registration: Code
    seats: Annotated[int, Field(ge=1, le=100)]
    hired: bool
    contractor: Name | None
    off_road: bool
    checks: list[Check]
    version: Version = 0


class Vehicle(Output):
    id: UUID
    campus_id: UUID
    registration: str
    seats: int
    hired: bool
    contractor: str | None
    off_road: bool
    checks: list[str]
    papers_due: int
    version: int


class VehicleList(Output):
    items: list[Vehicle]


class CrewWrite(Input):
    campus_id: UUID
    kind: Kind
    staff_id: UUID | None
    full_name: Name | None
    user_id: UUID | None
    licence_number: Code | None
    status: Status
    version: Version = 0


class Crew(Output):
    id: UUID
    campus_id: UUID
    kind: Kind
    staff_id: UUID | None
    full_name: str | None
    name: str
    user_id: UUID | None
    licence_number: str | None  # never filled in; see the licence operation
    status: Status
    papers_due: int
    version: int


class CrewList(Output):
    items: list[Crew]


class StaffChoice(Output):
    staff_id: UUID
    name: str
    user_id: UUID | None


class AccountChoice(Output):
    user_id: UUID
    name: str


class CrewChoices(Output):
    staff: list[StaffChoice]
    accounts: list[AccountChoice]


class Licence(Output):
    licence_number: str | None


class Paper(Output):
    id: UUID
    vehicle_id: UUID | None
    crew_id: UUID | None
    kind: str
    number: str | None
    ends_on: date
    has_file: bool
    owner: str


class PaperList(Output):
    items: list[Paper]


class PaperWrite(Input):
    vehicle_id: UUID | None = None
    crew_id: UUID | None = None
    kind: Code
    number: Code | None = None
    ends_on: date


class Stop(Input):
    id: UUID | None = None
    name: Name
    morning_at: Clock | None
    afternoon_at: Clock | None


class StopOut(Output):
    id: UUID
    name: str
    morning_at: str | None
    afternoon_at: str | None


class RouteWrite(Input):
    campus_id: UUID
    name: Name
    vehicle_id: UUID | None
    driver_id: UUID | None
    attendant_id: UUID | None
    status: Status
    reason: Text | None = None
    version: Version = 0


class Route(Output):
    id: UUID
    campus_id: UUID
    name: str
    vehicle_id: UUID | None
    driver_id: UUID | None
    attendant_id: UUID | None
    status: Status
    stops: list[StopOut]
    seats: int | None
    students: int
    version: int


class RouteList(Output):
    items: list[Route]


class StopsSave(Input):
    stops: Annotated[list[Stop], Field(max_length=60)]
    version: Version


class Allocation(Output):
    id: UUID
    student_id: UUID
    student_name: str
    route_id: UUID
    route_name: str
    board_stop_id: UUID | None
    leave_stop_id: UUID | None
    starts_on: date
    ends_on: date | None
    version: int


class AllocationList(Output):
    items: list[Allocation]
    next_cursor: str | None


class AllocationWrite(Input):
    student_id: UUID
    route_id: UUID
    board_stop_id: UUID | None = None
    leave_stop_id: UUID | None = None
    starts_on: date


class AllocationEnd(Input):
    ends_on: date
    version: Version


class ChargeResult(Output):
    allocation: Allocation
    charged: int
    reversals_asked: int


class StopAmountOut(Output):
    stop_id: UUID
    route_name: str
    stop_name: str
    amount: int | None


class Amounts(Output):
    year_id: UUID
    items: list[StopAmountOut]


class StopAmountIn(Input):
    stop_id: UUID
    amount: Money


class AmountsSave(Input):
    items: Annotated[list[StopAmountIn], Field(max_length=2000)]


class Mismatch(Output):
    student_id: UUID
    full_name: str
    instalment: str
    charged: int | None
    expected: int | None
    waiting_approval: bool


class Mismatches(Output):
    items: list[Mismatch]


class ChargeAgain(Input):
    student_ids: Annotated[list[UUID], Field(min_length=1, max_length=500)]


class Charged(Output):
    charged: int


class TripSummary(Output):
    route_id: UUID
    route_name: str
    direction: Direction
    on: date
    trip_id: UUID | None
    students: int
    boarded: int
    closed: bool


class TripList(Output):
    items: list[TripSummary]


class TripOpen(Input):
    route_id: UUID
    on: date
    direction: Direction


class TripStudent(Output):
    student_id: UUID
    name: str
    stop: str
    absent: bool
    mark: MarkKind | None
    at: datetime | None
    by: str | None


class Trip(Output):
    id: UUID
    route_id: UUID
    route_name: str
    on: date
    direction: Direction
    vehicle_id: UUID | None
    driver_id: UUID | None
    attendant_id: UUID | None
    closed: bool
    version: int
    students: list[TripStudent]


class MarkSave(Input):
    student_id: UUID
    mark: MarkKind
    reason: Reason | None = None


class TripChange(Input):
    vehicle_id: UUID | None = None
    driver_id: UUID | None = None
    attendant_id: UUID | None = None
    reason: Text
    version: Version


class VersionOnly(Input):
    version: Version


class SafetyEvent(Output):
    id: UUID
    vehicle_id: UUID | None
    route_id: UUID | None
    at: datetime
    kind: EventKind
    what: str
    action: str
    told: str
    by: str


class SafetyEventList(Output):
    items: list[SafetyEvent]
    next_cursor: str | None


class SafetyEventWrite(Input):
    vehicle_id: UUID | None = None
    route_id: UUID | None = None
    at: datetime
    kind: EventKind
    what: Text
    action: Text
    told: Text


class Maintenance(Output):
    id: UUID
    vehicle_id: UUID
    on: date
    kind: Work
    what: str
    cost: int
    next_due_on: date | None


class MaintenanceList(Output):
    items: list[Maintenance]


class MaintenanceWrite(Input):
    on: date
    kind: Work
    what: Text
    cost: Money
    next_due_on: date | None = None


class DeviceSave(Input):
    device_id: Code | None


class Position(Output):
    vehicle_id: UUID
    registration: str
    device_id: str | None
    latitude: float | None
    longitude: float | None
    seen_at: datetime | None
    old: bool


class PositionList(Output):
    items: list[Position]


class AtStop(Output):
    stop: str
    at: str | None


class FamilyMark(Output):
    on: date
    direction: Direction
    mark: MarkKind
    at: datetime


class FamilyTransport(Output):
    using: bool
    route: str | None
    vehicle: str | None
    driver: str | None
    attendant: str | None
    board: AtStop | None
    leave: AtStop | None
    marks: list[FamilyMark]
