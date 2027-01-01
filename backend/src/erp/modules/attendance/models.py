"""Tables of data-model.md. The rule on overlapping leave is in migration 0012."""

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    ARRAY,
    CheckConstraint,
    ForeignKeyConstraint,
    Index,
    Integer,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from erp.core.database import Base, Identified, Tenant, Timestamps, tenant_fk

STATUS = "('present','absent','late','half_day','leave')"
KIND = "kind IN ('illness','family','travel','religious','other')"


def linked(columns: list[str], table: str, target: list[str], name: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["organization_id", *columns],
        [f"{table}.{c}" for c in ["organization_id", *target]],
        name=name,
    )


class Versioned:
    version: Mapped[int] = mapped_column(default=1, server_default="1")


class AttendanceSettings(Tenant, Versioned, Timestamps, Base):
    __tablename__ = "attendance_settings"
    __table_args__ = (
        tenant_fk("school_id", "schools"),
        CheckConstraint("edit_days BETWEEN 0 AND 7", name="edit_days"),
        CheckConstraint("low_percentage BETWEEN 1 AND 100", name="low_percentage"),
    )
    school_id: Mapped[UUID] = mapped_column(primary_key=True)
    edit_days: Mapped[int]
    low_percentage: Mapped[int | None]


class SchoolDayYear(Tenant, Versioned, Timestamps, Base):
    """The version of a year's weekly days off."""

    __tablename__ = "school_day_years"
    __table_args__ = (tenant_fk("year_id", "academic_years"),)
    year_id: Mapped[UUID] = mapped_column(primary_key=True)


class WeeklyDayOff(Tenant, Base):
    __tablename__ = "weekly_days_off"
    __table_args__ = (
        tenant_fk("year_id", "academic_years"),
        CheckConstraint("weekday BETWEEN 1 AND 7", name="weekday"),
    )
    year_id: Mapped[UUID] = mapped_column(primary_key=True)
    weekday: Mapped[int] = mapped_column(primary_key=True)
    weeks: Mapped[list[int]] = mapped_column(ARRAY(Integer))  # empty for every week


class CalendarDay(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "calendar_days"
    __table_args__ = (
        UniqueConstraint("organization_id", "school_id", "id"),
        linked(
            ["school_id", "year_id"], "academic_years", ["school_id", "id"], "fk_calendar_days_year"
        ),
        linked(
            ["school_id", "campus_id"], "campuses", ["school_id", "id"], "fk_calendar_days_campus"
        ),
        CheckConstraint("kind IN ('holiday','working_day')", name="kind"),
        CheckConstraint("ends_on >= starts_on", name="dates"),
    )
    school_id: Mapped[UUID]
    year_id: Mapped[UUID]
    kind: Mapped[str]
    name: Mapped[str]
    starts_on: Mapped[date]
    ends_on: Mapped[date]
    campus_id: Mapped[UUID | None]


class CalendarDayClass(Tenant, Base):
    __tablename__ = "calendar_day_classes"
    __table_args__ = (
        linked(
            ["school_id", "calendar_day_id"],
            "calendar_days",
            ["school_id", "id"],
            "fk_calendar_day_classes_day",
        ),
        linked(
            ["school_id", "class_id"],
            "classes",
            ["school_id", "id"],
            "fk_calendar_day_classes_class",
        ),
    )
    calendar_day_id: Mapped[UUID] = mapped_column(primary_key=True)
    class_id: Mapped[UUID] = mapped_column(primary_key=True)
    school_id: Mapped[UUID]


class Register(Identified, Tenant, Versioned, Timestamps, Base):
    """The attendance of one section on one day. Without a row, the section is not marked."""

    __tablename__ = "registers"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "section_id", "on", name="uq_registers_day"),
        Index("ix_registers_campus", "organization_id", "campus_id", "on"),
        Index("ix_registers_year", "organization_id", "year_id"),
        linked(
            ["school_id", "year_id"], "academic_years", ["school_id", "id"], "fk_registers_year"
        ),
        linked(
            ["year_class_id", "section_id"],
            "sections",
            ["year_class_id", "id"],
            "fk_registers_section",
        ),
        tenant_fk("marked_by", "users"),
    )
    school_id: Mapped[UUID]
    campus_id: Mapped[UUID]
    year_id: Mapped[UUID]
    year_class_id: Mapped[UUID]
    section_id: Mapped[UUID]
    on: Mapped[date]
    marked_by: Mapped[UUID]
    marked_at: Mapped[datetime]
    marked_later: Mapped[bool]


class Mark(Tenant, Base):
    __tablename__ = "marks"
    __table_args__ = (
        Index("ix_marks_student", "organization_id", "student_id"),
        tenant_fk("register_id", "registers"),
        tenant_fk("student_id", "students"),
        CheckConstraint(f"status IN {STATUS}", name="status"),
        CheckConstraint("arrived_at IS NULL OR status = 'late'", name="arrived_at"),
    )
    register_id: Mapped[UUID] = mapped_column(primary_key=True)
    student_id: Mapped[UUID] = mapped_column(primary_key=True)
    status: Mapped[str]
    arrived_at: Mapped[str | None]


class MarkChange(Identified, Tenant, Base):
    """Rows are only added."""

    __tablename__ = "mark_changes"
    __table_args__ = (
        Index("ix_mark_changes_register", "organization_id", "register_id"),
        tenant_fk("register_id", "registers"),
        tenant_fk("student_id", "students"),
        tenant_fk("changed_by", "users"),
    )
    register_id: Mapped[UUID]
    student_id: Mapped[UUID]
    before: Mapped[str | None]
    after: Mapped[str]
    reason: Mapped[str | None]
    changed_by: Mapped[UUID]
    changed_at: Mapped[datetime] = mapped_column(server_default=func.now())


class AbsenceContact(Identified, Tenant, Base):
    """Rows are only added. The latest is shown."""

    __tablename__ = "absence_contacts"
    __table_args__ = (
        Index("ix_absence_contacts_register", "organization_id", "register_id"),
        tenant_fk("register_id", "registers"),
        tenant_fk("student_id", "students"),
        tenant_fk("recorded_by", "users"),
        CheckConstraint("result IN ('reached','not_reached','wrong_number')", name="result"),
        CheckConstraint(KIND, name="kind"),
    )
    register_id: Mapped[UUID]
    student_id: Mapped[UUID]
    result: Mapped[str]
    kind: Mapped[str | None]
    note: Mapped[str | None]
    recorded_by: Mapped[UUID]
    recorded_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Leave(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "leaves"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        Index("ix_leaves_student", "organization_id", "student_id"),
        tenant_fk("student_id", "students"),
        tenant_fk("school_id", "schools"),
        tenant_fk("recorded_by", "users"),
        CheckConstraint("last_day >= first_day", name="dates"),
        CheckConstraint(KIND, name="kind"),
        CheckConstraint("status IN ('active','cancelled')", name="status"),
    )
    student_id: Mapped[UUID]
    school_id: Mapped[UUID]
    first_day: Mapped[date]
    last_day: Mapped[date]
    kind: Mapped[str]
    asked_by: Mapped[str]
    note: Mapped[str | None]
    status: Mapped[str] = mapped_column(default="active")
    recorded_by: Mapped[UUID]


class LeaveRequest(Identified, Tenant, Versioned, Timestamps, Base):
    """What a guardian asked for in the portal. Accepting it records leave."""

    __tablename__ = "leave_requests"
    __table_args__ = (
        Index("ix_leave_requests_student", "organization_id", "student_id"),
        Index("ix_leave_requests_campus", "organization_id", "campus_id", "status"),
        tenant_fk("student_id", "students"),
        linked(
            ["school_id", "campus_id"], "campuses", ["school_id", "id"], "fk_leave_requests_campus"
        ),
        tenant_fk("asked_by", "users"),
        tenant_fk("decided_by", "users"),
        tenant_fk("leave_id", "leaves"),
        CheckConstraint("last_day >= first_day AND last_day - first_day < 366", name="dates"),
        CheckConstraint(KIND, name="kind"),
        CheckConstraint("status IN ('waiting','accepted','refused','withdrawn')", name="status"),
        CheckConstraint(
            "(status IN ('accepted','refused')) = (decided_by IS NOT NULL)", name="decided"
        ),
        CheckConstraint("(status = 'accepted') = (leave_id IS NOT NULL)", name="leave"),
        CheckConstraint("status <> 'refused' OR answer IS NOT NULL", name="answer"),
    )
    student_id: Mapped[UUID]
    school_id: Mapped[UUID]
    campus_id: Mapped[UUID]
    first_day: Mapped[date]
    last_day: Mapped[date]
    kind: Mapped[str]
    note: Mapped[str | None]
    status: Mapped[str] = mapped_column(default="waiting")
    asked_by: Mapped[UUID]
    decided_by: Mapped[UUID | None]
    decided_at: Mapped[datetime | None]
    answer: Mapped[str | None]
    leave_id: Mapped[UUID | None]


TABLES = (
    "attendance_settings",
    "school_day_years",
    "weekly_days_off",
    "calendar_days",
    "calendar_day_classes",
    "registers",
    "marks",
    "mark_changes",
    "absence_contacts",
    "leaves",
    "leave_requests",
)
