"""Tables of specs/011-transport/data-model.md."""

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import BigInteger, CheckConstraint, Index, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from erp.core.database import Base, Identified, Tenant, Timestamps, tenant_fk

CHECKS = ("gps", "camera", "speed_governor", "attendant")
DIRECTIONS = ("morning", "afternoon")
MARKS = ("boarded", "not_boarded", "handed_over")


class Versioned:
    version: Mapped[int] = mapped_column(default=1, server_default="1")


class Settings(Tenant, Versioned, Timestamps, Base):
    __tablename__ = "transport_settings"
    __table_args__ = (
        tenant_fk("school_id", "schools"),
        CheckConstraint("one_way_percent BETWEEN 1 AND 100", name="one_way"),
        CheckConstraint("warning_days BETWEEN 1 AND 180", name="warning"),
    )
    school_id: Mapped[UUID] = mapped_column(primary_key=True)
    enabled: Mapped[bool] = mapped_column(default=False, server_default="false")
    fee_head_id: Mapped[UUID | None]
    one_way_percent: Mapped[int] = mapped_column(default=100, server_default="100")
    warning_days: Mapped[int] = mapped_column(default=30, server_default="30")
    provider: Mapped[str | None]  # of the tracking devices
    key_id: Mapped[str | None]
    secret: Mapped[bytes | None]


class Vehicle(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "transport_vehicles"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "school_id", "registration", name="uq_vehicle_number"),
        tenant_fk("school_id", "schools"),
        CheckConstraint("seats > 0", name="seats"),
    )
    school_id: Mapped[UUID]
    campus_id: Mapped[UUID]
    registration: Mapped[str]
    seats: Mapped[int]
    hired: Mapped[bool] = mapped_column(default=False, server_default="false")
    contractor: Mapped[str | None]
    off_road: Mapped[bool] = mapped_column(default=False, server_default="false")
    checks: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default="[]")


class Crew(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "transport_crew"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        tenant_fk("school_id", "schools"),
        tenant_fk("staff_id", "staff"),
        tenant_fk("user_id", "users"),
        CheckConstraint("kind IN ('driver','attendant')", name="kind"),
        CheckConstraint("status IN ('active','inactive')", name="status"),
    )
    school_id: Mapped[UUID]
    campus_id: Mapped[UUID]
    kind: Mapped[str]
    staff_id: Mapped[UUID | None]
    user_id: Mapped[UUID | None]
    name: Mapped[str]
    licence_number: Mapped[bytes | None]  # encrypted
    status: Mapped[str] = mapped_column(default="active")


class Paper(Identified, Tenant, Timestamps, Base):
    __tablename__ = "transport_papers"
    __table_args__ = (
        tenant_fk("vehicle_id", "transport_vehicles"),
        tenant_fk("crew_id", "transport_crew"),
        CheckConstraint("num_nonnulls(vehicle_id, crew_id) = 1", name="one_owner"),
        Index("ix_transport_papers", "organization_id", "school_id", "ends_on"),
    )
    school_id: Mapped[UUID]
    vehicle_id: Mapped[UUID | None]
    crew_id: Mapped[UUID | None]
    kind: Mapped[str]
    number: Mapped[str | None]
    ends_on: Mapped[date]
    file_key: Mapped[str | None]
    media_type: Mapped[str | None]
    warned_soon: Mapped[bool] = mapped_column(default=False, server_default="false")
    warned_ended: Mapped[bool] = mapped_column(default=False, server_default="false")


class Route(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "transport_routes"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "school_id", "name", name="uq_route_name"),
        tenant_fk("school_id", "schools"),
        tenant_fk("vehicle_id", "transport_vehicles"),
        tenant_fk("driver_id", "transport_crew"),
        tenant_fk("attendant_id", "transport_crew"),
        CheckConstraint("status IN ('active','inactive')", name="status"),
    )
    school_id: Mapped[UUID]
    campus_id: Mapped[UUID]
    name: Mapped[str]
    vehicle_id: Mapped[UUID | None]
    driver_id: Mapped[UUID | None]
    attendant_id: Mapped[UUID | None]
    status: Mapped[str] = mapped_column(default="active")


class Stop(Identified, Tenant, Timestamps, Base):
    __tablename__ = "transport_stops"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        tenant_fk("route_id", "transport_routes"),
        CheckConstraint("status IN ('active','removed')", name="status"),
        Index("ix_transport_stops", "organization_id", "route_id", "position"),
    )
    route_id: Mapped[UUID]
    position: Mapped[int]
    name: Mapped[str]
    morning_at: Mapped[str | None]  # HH:MM
    afternoon_at: Mapped[str | None]
    status: Mapped[str] = mapped_column(default="active")


class StopAmount(Tenant, Base):
    """What one instalment of transport costs from this stop, in paise."""

    __tablename__ = "transport_stop_amounts"
    __table_args__ = (
        tenant_fk("stop_id", "transport_stops"),
        tenant_fk("year_id", "academic_years"),
        CheckConstraint("amount >= 0", name="amount"),
    )
    stop_id: Mapped[UUID] = mapped_column(primary_key=True)
    year_id: Mapped[UUID] = mapped_column(primary_key=True)
    amount: Mapped[int] = mapped_column(BigInteger)


class Allocation(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "transport_allocations"
    __table_args__ = (
        tenant_fk("school_id", "schools"),
        tenant_fk("student_id", "students"),
        tenant_fk("route_id", "transport_routes"),
        tenant_fk("board_stop_id", "transport_stops"),
        tenant_fk("leave_stop_id", "transport_stops"),
        CheckConstraint("num_nonnulls(board_stop_id, leave_stop_id) > 0", name="a_stop"),
        CheckConstraint("ends_on IS NULL OR ends_on >= starts_on - 1", name="dates"),
        Index("ix_transport_allocations_route", "organization_id", "route_id"),
        Index("ix_transport_allocations_student", "organization_id", "student_id"),
    )
    school_id: Mapped[UUID]
    student_id: Mapped[UUID]
    route_id: Mapped[UUID]
    board_stop_id: Mapped[UUID | None]  # in the morning
    leave_stop_id: Mapped[UUID | None]  # in the afternoon
    starts_on: Mapped[date]
    ends_on: Mapped[date | None]


class Trip(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "transport_trips"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "route_id", "on", "direction", name="uq_trip"),
        tenant_fk("route_id", "transport_routes"),
        tenant_fk("vehicle_id", "transport_vehicles"),
        tenant_fk("driver_id", "transport_crew"),
        tenant_fk("attendant_id", "transport_crew"),
        CheckConstraint("direction IN ('morning','afternoon')", name="direction"),
    )
    route_id: Mapped[UUID]
    on: Mapped[date]
    direction: Mapped[str]
    vehicle_id: Mapped[UUID | None]
    driver_id: Mapped[UUID | None]
    attendant_id: Mapped[UUID | None]
    reason: Mapped[str | None]  # of another vehicle or crew
    closed_at: Mapped[datetime | None]
    closed_by: Mapped[UUID | None]


class Mark(Identified, Tenant, Base):
    """Only added: the newest for a student of a trip counts."""

    __tablename__ = "transport_marks"
    __table_args__ = (
        tenant_fk("trip_id", "transport_trips"),
        tenant_fk("student_id", "students"),
        tenant_fk("by", "users"),
        CheckConstraint("mark IN ('boarded','not_boarded','handed_over')", name="mark"),
        Index("ix_transport_marks", "organization_id", "trip_id", "id"),
    )
    trip_id: Mapped[UUID]
    student_id: Mapped[UUID]
    mark: Mapped[str]
    at: Mapped[datetime] = mapped_column(server_default=func.now())
    by: Mapped[UUID]
    reason: Mapped[str | None]


class SafetyEvent(Identified, Tenant, Base):
    __tablename__ = "transport_events"
    __table_args__ = (
        tenant_fk("school_id", "schools"),
        tenant_fk("vehicle_id", "transport_vehicles"),
        tenant_fk("route_id", "transport_routes"),
        tenant_fk("by", "users"),
        CheckConstraint("kind IN ('breakdown','accident','safety','other')", name="kind"),
        Index("ix_transport_events", "organization_id", "school_id", "id"),
    )
    school_id: Mapped[UUID]
    campus_id: Mapped[UUID | None]
    vehicle_id: Mapped[UUID | None]
    route_id: Mapped[UUID | None]
    at: Mapped[datetime]
    kind: Mapped[str]
    what: Mapped[str]
    action: Mapped[str]
    told: Mapped[str]
    by: Mapped[UUID]


class Maintenance(Identified, Tenant, Base):
    __tablename__ = "transport_maintenance"
    __table_args__ = (
        tenant_fk("vehicle_id", "transport_vehicles"),
        tenant_fk("by", "users"),
        CheckConstraint("kind IN ('service','repair')", name="kind"),
        CheckConstraint("cost >= 0", name="cost"),
        Index("ix_transport_maintenance", "organization_id", "vehicle_id"),
    )
    vehicle_id: Mapped[UUID]
    on: Mapped[date]
    kind: Mapped[str]
    what: Mapped[str]
    cost: Mapped[int] = mapped_column(BigInteger)
    next_due_on: Mapped[date | None]
    by: Mapped[UUID]


class Device(Tenant, Timestamps, Base):
    """The tracking device of a vehicle, and only its last known place (research R8)."""

    __tablename__ = "transport_devices"
    __table_args__ = (tenant_fk("vehicle_id", "transport_vehicles"),)
    vehicle_id: Mapped[UUID] = mapped_column(primary_key=True)
    device_id: Mapped[str]
    latitude: Mapped[float | None]
    longitude: Mapped[float | None]
    seen_at: Mapped[datetime | None]


TABLES = tuple(
    m.__tablename__
    for m in (
        Settings, Vehicle, Crew, Paper, Route, Stop, StopAmount, Allocation, Trip, Mark,
        SafetyEvent, Maintenance, Device,
    )
)  # fmt: skip
ADD_ONLY = (Mark.__tablename__, SafetyEvent.__tablename__)
