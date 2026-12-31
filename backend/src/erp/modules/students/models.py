"""Tables of data-model.md. Rules on overlapping dates and shared numbers are in migration 0009."""

from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Index, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from erp.core.database import Base, Identified, Tenant, Timestamps, tenant_fk


def linked(
    columns: list[str], table: str, target: list[str], name: str, *, later: bool = False
) -> ForeignKeyConstraint:
    """A reference that also proves the organization, and the school or student it belongs to."""
    return ForeignKeyConstraint(
        ["organization_id", *columns],
        [f"{table}.{c}" for c in ["organization_id", *target]],
        name=name,
        use_alter=later,
    )


class Versioned:
    version: Mapped[int] = mapped_column(default=1, server_default="1")


class Switchable:
    status: Mapped[str] = mapped_column(default="active", server_default="active")


class Student(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "students"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        Index("ix_students_name", "organization_id", "search_name"),
        Index("ix_students_same", "organization_id", "born_on", "search_name"),
        CheckConstraint("gender IN ('female','male','other','not_stated')", name="gender"),
    )
    full_name: Mapped[str]
    search_name: Mapped[str]
    born_on: Mapped[date]
    gender: Mapped[str]
    address: Mapped[str | None]
    mother_tongue: Mapped[str | None]
    nationality: Mapped[str | None]
    previous_school: Mapped[str | None]
    photo_file_key: Mapped[str | None]


class RestrictedDetails(Tenant, Versioned, Timestamps, Base):
    __tablename__ = "student_restricted_details"
    __table_args__ = (
        UniqueConstraint("organization_id", "student_id"),
        tenant_fk("student_id", "students"),
    )
    student_id: Mapped[UUID] = mapped_column(primary_key=True)
    contact_note: Mapped[str | None]
    pen: Mapped[str | None]
    apaar_id: Mapped[str | None]
    social_category: Mapped[str | None]


class Guardian(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "guardians"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        Index("ix_guardians_name", "organization_id", "search_name"),
        Index("ix_guardians_phone", "organization_id", "phone"),
    )
    full_name: Mapped[str]
    search_name: Mapped[str]
    phone: Mapped[str | None]
    other_phone: Mapped[str | None]
    email: Mapped[str | None]
    address: Mapped[str | None]
    occupation: Mapped[str | None]
    language: Mapped[str | None]


class GuardianLink(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "guardian_links"
    __table_args__ = (
        UniqueConstraint("organization_id", "student_id", "guardian_id", name="uq_guardian_links"),
        Index(
            "uq_guardian_links_main",
            "organization_id",
            "student_id",
            unique=True,
            postgresql_where=text("is_main"),
        ),
        Index("ix_guardian_links_guardian", "organization_id", "guardian_id"),
        tenant_fk("student_id", "students"),
        tenant_fk("guardian_id", "guardians"),
        CheckConstraint(
            "relationship IN ('mother','father','grandparent','sibling','relative',"
            "'legal_guardian','other')",
            name="relationship",
        ),
    )
    student_id: Mapped[UUID]
    guardian_id: Mapped[UUID]
    relationship: Mapped[str]
    is_main: Mapped[bool]
    is_emergency: Mapped[bool]


class StudentSettings(Tenant, Versioned, Timestamps, Base):
    __tablename__ = "student_settings"
    __table_args__ = (tenant_fk("school_id", "schools"),)
    school_id: Mapped[UUID] = mapped_column(primary_key=True)
    number_prefix: Mapped[str] = mapped_column(default="")
    number_digits: Mapped[int] = mapped_column(default=4)
    next_number: Mapped[int] = mapped_column(default=1)
    pen: Mapped[bool] = mapped_column(default=False)
    apaar_id: Mapped[bool] = mapped_column(default=False)
    social_category: Mapped[bool] = mapped_column(default=False)


class AdmissionNumber(Tenant, Base):
    """Every number ever used in a school. Rows are never changed or deleted."""

    __tablename__ = "admission_numbers"
    __table_args__ = (
        UniqueConstraint("organization_id", "school_id", "key"),
        tenant_fk("school_id", "schools"),
    )
    school_id: Mapped[UUID] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(primary_key=True)


class House(Identified, Tenant, Versioned, Switchable, Timestamps, Base):
    __tablename__ = "houses"
    __table_args__ = (
        UniqueConstraint("organization_id", "school_id", "id"),
        UniqueConstraint("organization_id", "school_id", "name", name="uq_houses_name"),
        tenant_fk("school_id", "schools"),
        CheckConstraint("status IN ('active','inactive')", name="status"),
    )
    school_id: Mapped[UUID]
    name: Mapped[str]


class Admission(Identified, Tenant, Versioned, Timestamps, Base):
    """A student's stay at one school."""

    __tablename__ = "admissions"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "student_id", "id"),
        UniqueConstraint("organization_id", "school_id", "number_key", name="uq_admissions_number"),
        UniqueConstraint(
            "organization_id", "school_id", "certificate_key", name="uq_admissions_certificate"
        ),
        Index("ix_admissions_student", "organization_id", "student_id"),
        Index("ix_admissions_campus", "organization_id", "campus_id"),
        Index(
            "uq_admissions_latest",
            "organization_id",
            "student_id",
            unique=True,
            postgresql_where=text("latest"),
        ),
        tenant_fk("student_id", "students"),
        linked(["school_id", "campus_id"], "campuses", ["school_id", "id"], "fk_admissions_campus"),
        linked(["school_id", "house_id"], "houses", ["school_id", "id"], "fk_admissions_house"),
        linked(
            ["id", "certificate_document_id"],
            "student_documents",
            ["admission_id", "id"],
            "fk_admissions_certificate",
            later=True,
        ),
        CheckConstraint("last_day >= joined_on", name="dates"),
        CheckConstraint(
            "leaving_reason IN ('completed','other_school','moved_away','other')",
            name="leaving_reason",
        ),
    )
    student_id: Mapped[UUID]
    school_id: Mapped[UUID]
    campus_id: Mapped[UUID]
    number: Mapped[str]
    number_key: Mapped[str]
    joined_on: Mapped[date]
    last_day: Mapped[date | None]
    leaving_reason: Mapped[str | None]
    leaving_note: Mapped[str | None]
    certificate_number: Mapped[str | None]
    certificate_key: Mapped[str | None]
    certificate_issued_on: Mapped[date | None]
    certificate_document_id: Mapped[UUID | None]
    house_id: Mapped[UUID | None]
    # The latest stay of the student, and the latest one in this school.
    latest: Mapped[bool] = mapped_column(default=True)
    latest_in_school: Mapped[bool] = mapped_column(default=True)
    # What this school may still see after the student has joined another one (research R1).
    kept_name: Mapped[str | None]
    kept_search_name: Mapped[str | None]
    kept_born_on: Mapped[date | None]
    kept_gender: Mapped[str | None]


class Enrolment(Identified, Tenant, Versioned, Timestamps, Base):
    """One place in one section, from the first to the last day."""

    __tablename__ = "enrolments"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        Index("ix_enrolments_section", "organization_id", "section_id"),
        Index("ix_enrolments_student", "organization_id", "student_id"),
        Index("ix_enrolments_year", "organization_id", "year_id"),
        linked(
            ["student_id", "admission_id"],
            "admissions",
            ["student_id", "id"],
            "fk_enrolments_admission",
        ),
        linked(
            ["school_id", "year_id"], "academic_years", ["school_id", "id"], "fk_enrolments_year"
        ),
        linked(
            ["year_class_id", "section_id"],
            "sections",
            ["year_class_id", "id"],
            "fk_enrolments_section",
        ),
        CheckConstraint("ends_on >= starts_on", name="dates"),
        CheckConstraint("roll_number BETWEEN 1 AND 9999", name="roll_number"),
    )
    student_id: Mapped[UUID]
    admission_id: Mapped[UUID]
    school_id: Mapped[UUID]
    year_id: Mapped[UUID]
    year_class_id: Mapped[UUID]
    section_id: Mapped[UUID]
    starts_on: Mapped[date]
    ends_on: Mapped[date]
    roll_number: Mapped[int | None]


class SubjectChoice(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "subject_choices"
    __table_args__ = (
        UniqueConstraint("organization_id", "year_class_id", "id"),
        UniqueConstraint(
            "organization_id", "student_id", "year_class_id", name="uq_subject_choices_student"
        ),
        tenant_fk("student_id", "students"),
        tenant_fk("year_class_id", "year_classes"),
        linked(
            ["year_class_id", "combination_id"],
            "subject_combinations",
            ["year_class_id", "id"],
            "fk_subject_choices_combination",
        ),
    )
    student_id: Mapped[UUID]
    year_class_id: Mapped[UUID]
    combination_id: Mapped[UUID | None]


class ChosenSubject(Tenant, Base):
    __tablename__ = "chosen_subjects"
    __table_args__ = (
        linked(
            ["year_class_id", "choice_id"],
            "subject_choices",
            ["year_class_id", "id"],
            "fk_chosen_subjects_choice",
        ),
        linked(
            ["year_class_id", "class_subject_id"],
            "class_subjects",
            ["year_class_id", "id"],
            "fk_chosen_subjects_subject",
        ),
        Index("ix_chosen_subjects_subject", "organization_id", "class_subject_id"),
    )
    choice_id: Mapped[UUID] = mapped_column(primary_key=True)
    class_subject_id: Mapped[UUID] = mapped_column(primary_key=True)
    year_class_id: Mapped[UUID]


class StudentDocument(Identified, Tenant, Base):
    __tablename__ = "student_documents"
    __table_args__ = (
        UniqueConstraint("organization_id", "admission_id", "id"),
        linked(
            ["student_id", "admission_id"],
            "admissions",
            ["student_id", "id"],
            "fk_student_documents_admission",
        ),
        tenant_fk("added_by", "users"),
        CheckConstraint("media_type IN ('application/pdf','image/jpeg')", name="media_type"),
    )
    student_id: Mapped[UUID]
    admission_id: Mapped[UUID]
    name: Mapped[str]
    file_key: Mapped[str]
    media_type: Mapped[str]
    size: Mapped[int]
    added_by: Mapped[UUID]
    added_at: Mapped[datetime] = mapped_column(server_default=func.now())


class ConsentPurpose(Identified, Tenant, Versioned, Switchable, Timestamps, Base):
    __tablename__ = "consent_purposes"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "school_id", "name", name="uq_consent_purposes_name"),
        tenant_fk("school_id", "schools"),
        CheckConstraint("status IN ('active','inactive')", name="status"),
    )
    school_id: Mapped[UUID]
    name: Mapped[str]
    description: Mapped[str]


class Consent(Identified, Tenant, Base):
    """Rows are only added. The latest one is the present state (research R14)."""

    __tablename__ = "consents"
    __table_args__ = (
        Index("ix_consents_student", "organization_id", "student_id"),
        linked(
            ["student_id", "admission_id"],
            "admissions",
            ["student_id", "id"],
            "fk_consents_admission",
        ),
        tenant_fk("purpose_id", "consent_purposes"),
        tenant_fk("recorded_by", "users"),
        CheckConstraint("method IN ('paper','in_person','email','phone')", name="method"),
        CheckConstraint(
            "(purpose_id IS NULL AND state = 'received')"
            " OR (purpose_id IS NOT NULL AND state IN ('given','withdrawn'))",
            name="state",
        ),
    )
    student_id: Mapped[UUID]
    admission_id: Mapped[UUID]
    purpose_id: Mapped[UUID | None]
    guardian_id: Mapped[UUID]  # kept after the guardian is removed, so not a reference
    guardian_name: Mapped[str]
    state: Mapped[str]
    on: Mapped[date]
    method: Mapped[str]
    recorded_by: Mapped[UUID]
    recorded_at: Mapped[datetime] = mapped_column(server_default=func.now())


class StudentImport(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "student_imports"
    __table_args__ = (
        linked(
            ["school_id", "campus_id"], "campuses", ["school_id", "id"], "fk_student_imports_campus"
        ),
        linked(
            ["school_id", "year_id"],
            "academic_years",
            ["school_id", "id"],
            "fk_student_imports_year",
        ),
        tenant_fk("started_by", "users"),
        tenant_fk("confirmed_by", "users"),
        CheckConstraint(
            "status IN ('checking','problems','ready','saving','saved','cancelled','expired',"
            "'failed')",
            name="status",
        ),
    )
    school_id: Mapped[UUID]
    campus_id: Mapped[UUID]
    year_id: Mapped[UUID]
    file_name: Mapped[str]
    file_key: Mapped[str | None]
    status: Mapped[str] = mapped_column(default="checking")
    counts: Mapped[dict[str, Any]] = mapped_column(server_default=text("'{}'::jsonb"))
    result: Mapped[dict[str, Any]] = mapped_column(server_default=text("'{}'::jsonb"))
    separate: Mapped[dict[str, Any]] = mapped_column(server_default=text("'{}'::jsonb"))
    started_by: Mapped[UUID]
    confirmed_by: Mapped[UUID | None]


TABLES = (
    "students",
    "student_restricted_details",
    "guardians",
    "guardian_links",
    "student_settings",
    "admission_numbers",
    "houses",
    "admissions",
    "enrolments",
    "subject_choices",
    "chosen_subjects",
    "student_documents",
    "consent_purposes",
    "consents",
    "student_imports",
)
