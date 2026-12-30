"""Tables of data-model.md. Rules on overlapping dates are in migration 0007."""

from datetime import date
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from erp.core.database import Base, Identified, Tenant, Timestamps, tenant_fk

ACTIVE = "status IN ('active','inactive')"


def linked(columns: list[str], table: str, target: list[str] | None = None) -> ForeignKeyConstraint:
    """A reference that also proves the organization, and the school or class it belongs to."""
    names = ["organization_id", *columns]
    return ForeignKeyConstraint(
        names, [f"{table}.{c}" for c in ["organization_id", *(target or columns)]]
    )


class Versioned:
    version: Mapped[int] = mapped_column(default=1, server_default="1")


class Switchable:
    status: Mapped[str] = mapped_column(default="active", server_default="active")


class AcademicYear(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "academic_years"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "school_id", "id"),
        UniqueConstraint("organization_id", "school_id", "name", name="uq_academic_years_name"),
        Index(
            "uq_academic_years_current",
            "organization_id",
            "school_id",
            unique=True,
            postgresql_where=text("status = 'current'"),
        ),
        tenant_fk("school_id", "schools"),
        CheckConstraint("status IN ('planned','current','closed','reopened')", name="status"),
        CheckConstraint("ends_on > starts_on", name="dates"),
    )
    school_id: Mapped[UUID]
    name: Mapped[str]
    starts_on: Mapped[date]
    ends_on: Mapped[date]
    status: Mapped[str] = mapped_column(default="planned", server_default="planned")


class Term(Identified, Tenant, Timestamps, Base):
    __tablename__ = "terms"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        # Checked when the transaction ends, so that two terms can exchange names or dates.
        UniqueConstraint(
            "organization_id",
            "year_id",
            "name",
            name="uq_terms_name",
            deferrable=True,
            initially="DEFERRED",
        ),
        tenant_fk("year_id", "academic_years"),
        CheckConstraint("ends_on > starts_on", name="dates"),
    )
    year_id: Mapped[UUID]
    name: Mapped[str]
    starts_on: Mapped[date]
    ends_on: Mapped[date]


class SchoolBoard(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "school_boards"
    __table_args__ = (
        UniqueConstraint("organization_id", "school_id", "id"),
        UniqueConstraint("organization_id", "school_id", "name", name="uq_school_boards_name"),
        tenant_fk("school_id", "schools"),
    )
    school_id: Mapped[UUID]
    name: Mapped[str]
    board_key: Mapped[str | None]


class SchoolClass(Identified, Tenant, Versioned, Switchable, Timestamps, Base):
    __tablename__ = "classes"
    __table_args__ = (
        UniqueConstraint("organization_id", "school_id", "id"),
        UniqueConstraint(
            "organization_id", "school_id", "board_id", "name", name="uq_classes_name"
        ),
        linked(["school_id", "board_id"], "school_boards", ["school_id", "id"]),
        CheckConstraint(ACTIVE, name="status"),
    )
    school_id: Mapped[UUID]
    board_id: Mapped[UUID]
    name: Mapped[str]
    position: Mapped[int]


class Subject(Identified, Tenant, Versioned, Switchable, Timestamps, Base):
    __tablename__ = "subjects"
    __table_args__ = (
        UniqueConstraint("organization_id", "school_id", "id"),
        UniqueConstraint("organization_id", "school_id", "name", name="uq_subjects_name"),
        UniqueConstraint("organization_id", "school_id", "code", name="uq_subjects_code"),
        tenant_fk("school_id", "schools"),
        CheckConstraint(ACTIVE, name="status"),
    )
    school_id: Mapped[UUID]
    name: Mapped[str]
    code: Mapped[str | None]


class YearClass(Identified, Tenant, Versioned, Timestamps, Base):
    """A class in one year, under the names it had then."""

    __tablename__ = "year_classes"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "school_id", "id"),
        UniqueConstraint("organization_id", "year_id", "class_id", name="uq_year_classes_class"),
        linked(["school_id", "year_id"], "academic_years", ["school_id", "id"]),
        linked(["school_id", "class_id"], "classes", ["school_id", "id"]),
    )
    school_id: Mapped[UUID]
    year_id: Mapped[UUID]
    class_id: Mapped[UUID]
    class_name: Mapped[str]
    board_name: Mapped[str]
    position: Mapped[int]


class ClassSubject(Identified, Tenant, Switchable, Timestamps, Base):
    __tablename__ = "class_subjects"
    __table_args__ = (
        UniqueConstraint("organization_id", "year_class_id", "id"),
        UniqueConstraint(
            "organization_id", "year_class_id", "subject_id", name="uq_class_subjects_subject"
        ),
        linked(["school_id", "year_class_id"], "year_classes", ["school_id", "id"]),
        linked(["school_id", "subject_id"], "subjects", ["school_id", "id"]),
        CheckConstraint("requirement IN ('compulsory','optional')", name="requirement"),
        CheckConstraint(ACTIVE, name="status"),
    )
    school_id: Mapped[UUID]
    year_class_id: Mapped[UUID]
    subject_id: Mapped[UUID]
    subject_name: Mapped[str]
    subject_code: Mapped[str | None]
    requirement: Mapped[str]


class Combination(Identified, Tenant, Versioned, Switchable, Timestamps, Base):
    __tablename__ = "subject_combinations"
    __table_args__ = (
        UniqueConstraint("organization_id", "year_class_id", "id"),
        UniqueConstraint(
            "organization_id", "year_class_id", "name", name="uq_subject_combinations_name"
        ),
        tenant_fk("year_class_id", "year_classes"),
        CheckConstraint(ACTIVE, name="status"),
    )
    year_class_id: Mapped[UUID]
    name: Mapped[str]


class CombinationSubject(Base):
    __tablename__ = "combination_subjects"
    __table_args__ = (
        linked(
            ["year_class_id", "combination_id"], "subject_combinations", ["year_class_id", "id"]
        ),
        linked(["year_class_id", "class_subject_id"], "class_subjects", ["year_class_id", "id"]),
    )
    organization_id: Mapped[UUID] = mapped_column(primary_key=True)
    combination_id: Mapped[UUID] = mapped_column(primary_key=True)
    class_subject_id: Mapped[UUID] = mapped_column(primary_key=True)
    year_class_id: Mapped[UUID]


class Section(Identified, Tenant, Versioned, Switchable, Timestamps, Base):
    __tablename__ = "sections"
    __table_args__ = (
        UniqueConstraint("organization_id", "year_class_id", "id"),
        UniqueConstraint(
            "organization_id",
            "year_class_id",
            "campus_id",
            "name",
            name="uq_sections_name",
            postgresql_nulls_not_distinct=True,
        ),
        linked(["school_id", "year_class_id"], "year_classes", ["school_id", "id"]),
        linked(["school_id", "campus_id"], "campuses", ["school_id", "id"]),
        CheckConstraint("capacity BETWEEN 1 AND 500", name="capacity"),
        CheckConstraint(ACTIVE, name="status"),
    )
    school_id: Mapped[UUID]
    year_class_id: Mapped[UUID]
    campus_id: Mapped[UUID]
    name: Mapped[str | None]
    capacity: Mapped[int | None]
    medium: Mapped[str | None]
    room: Mapped[str | None]


class TeacherAssignment(Identified, Tenant, Timestamps, Base):
    __tablename__ = "teacher_assignments"
    __table_args__ = (
        Index("ix_teacher_assignments_section", "organization_id", "section_id"),
        Index("ix_teacher_assignments_user", "organization_id", "user_id"),
        linked(["year_class_id", "section_id"], "sections", ["year_class_id", "id"]),
        linked(["year_class_id", "class_subject_id"], "class_subjects", ["year_class_id", "id"]),
        tenant_fk("user_id", "users"),
        CheckConstraint("ends_on >= starts_on", name="dates"),
    )
    year_class_id: Mapped[UUID]
    section_id: Mapped[UUID]
    user_id: Mapped[UUID]
    class_subject_id: Mapped[UUID | None]
    starts_on: Mapped[date]
    ends_on: Mapped[date | None]
