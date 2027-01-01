"""Tables of data-model.md. Amounts are whole numbers of paise.

Applicants are kept apart from students until they are admitted (research R3).
"""

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from erp.core.database import Base, Identified, Tenant, Timestamps, tenant_fk

RELATIONSHIPS = "('mother','father','grandparent','sibling','relative','legal_guardian','other')"
GENDERS = "('female','male','other','not_stated')"
STATES = "('received','waiting_list','offered','accepted','admitted','not_selected','withdrawn')"
DOCUMENT_KINDS = (
    "('birth_certificate','previous_report','transfer_certificate','photograph',"
    "'address_proof','category_certificate','other')"
)


def linked(columns: list[str], table: str, target: list[str], name: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["organization_id", *columns],
        [f"{table}.{c}" for c in ["organization_id", *target]],
        name=name,
    )


class Versioned:
    version: Mapped[int] = mapped_column(default=1, server_default="1")


class AdmissionSettings(Tenant, Versioned, Timestamps, Base):
    __tablename__ = "admission_settings"
    __table_args__ = (
        tenant_fk("school_id", "schools"),
        CheckConstraint("keep_months BETWEEN 1 AND 24", name="keep_months"),
        CheckConstraint("offer_days BETWEEN 1 AND 90", name="offer_days"),
    )
    school_id: Mapped[UUID] = mapped_column(primary_key=True)
    enabled: Mapped[bool] = mapped_column(default=False, server_default="false")
    enquiry_form: Mapped[bool] = mapped_column(default=False, server_default="false")
    offer_days: Mapped[int] = mapped_column(default=7, server_default="7")
    keep_months: Mapped[int] = mapped_column(default=12, server_default="12")
    number_prefix: Mapped[str] = mapped_column(default="ADM", server_default="ADM")
    next_number: Mapped[int] = mapped_column(default=1, server_default="1")


class AdmissionNotice(Identified, Tenant, Base):
    __tablename__ = "admission_notices"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint(
            "organization_id", "school_id", "number", name="uq_admission_notices_number"
        ),
        tenant_fk("school_id", "schools"),
        tenant_fk("written_by", "users"),
        CheckConstraint("number >= 1", name="number"),
    )
    school_id: Mapped[UUID]
    number: Mapped[int]
    text: Mapped[str]
    written_by: Mapped[UUID]
    at: Mapped[datetime] = mapped_column(server_default=func.now())


class AdmissionRound(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "admission_rounds"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "school_id", "id"),
        UniqueConstraint(
            "organization_id", "school_id", "year_id", "name", name="uq_admission_rounds_name"
        ),
        linked(["school_id", "campus_id"], "campuses", ["school_id", "id"], "fk_rounds_campus"),
        linked(["school_id", "year_id"], "academic_years", ["school_id", "id"], "fk_rounds_year"),
        CheckConstraint("status IN ('draft','open','closed')", name="status"),
        CheckConstraint("closes_on >= opens_on", name="dates"),
    )
    school_id: Mapped[UUID]
    campus_id: Mapped[UUID]
    year_id: Mapped[UUID]
    name: Mapped[str]
    opens_on: Mapped[date]
    closes_on: Mapped[date]
    status: Mapped[str] = mapped_column(default="draft", server_default="draft")


class RoundClass(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "round_classes"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "school_id", "id"),
        UniqueConstraint("organization_id", "id", "young", name="uq_round_classes_young"),
        UniqueConstraint("organization_id", "round_id", "class_id", name="uq_round_classes_class"),
        linked(["school_id", "round_id"], "admission_rounds", ["school_id", "id"], "fk_rc_round"),
        linked(["school_id", "class_id"], "classes", ["school_id", "id"], "fk_rc_class"),
        tenant_fk("young_confirmed_by", "users"),
        CheckConstraint("seats >= 0", name="seats"),
        CheckConstraint("NOT (young AND steps_on)", name="no_screening"),
        CheckConstraint(
            "min_age_months IS NULL OR max_age_months IS NULL OR min_age_months <= max_age_months",
            name="ages",
        ),
        CheckConstraint(
            "(min_age_months IS NULL AND max_age_months IS NULL) OR reference_date IS NOT NULL",
            name="reference",
        ),
        CheckConstraint("application_fee > 0 AND admission_fee > 0", name="fees"),
    )
    school_id: Mapped[UUID]
    round_id: Mapped[UUID]
    class_id: Mapped[UUID]
    seats: Mapped[int]
    reference_date: Mapped[date | None]
    min_age_months: Mapped[int | None]
    max_age_months: Mapped[int | None]
    previous_class: Mapped[str | None]
    documents: Mapped[list[str]] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    application_fee: Mapped[int | None] = mapped_column(BigInteger)
    application_fee_name: Mapped[str | None]
    application_fee_required: Mapped[bool] = mapped_column(default=False, server_default="false")
    admission_fee: Mapped[int | None] = mapped_column(BigInteger)
    admission_fee_name: Mapped[str | None]
    young: Mapped[bool]  # one of classes 1 to 8
    young_confirmed_by: Mapped[UUID]
    steps_on: Mapped[bool] = mapped_column(default=False, server_default="false")


class Application(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "applications"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "school_id", "id"),
        UniqueConstraint("organization_id", "school_id", "number", name="uq_applications_number"),
        UniqueConstraint("organization_id", "student_id", name="uq_applications_student"),
        linked(
            ["school_id", "round_class_id"],
            "round_classes",
            ["school_id", "id"],
            "fk_applications_class",
        ),
        linked(
            ["school_id", "campus_id"], "campuses", ["school_id", "id"], "fk_applications_campus"
        ),
        tenant_fk("notice_id", "admission_notices"),
        tenant_fk("entered_by", "users"),
        tenant_fk("student_id", "students"),
        tenant_fk("admission_id", "admissions"),
        CheckConstraint(f"status IN {STATES}", name="status"),
        CheckConstraint(f"gender IN {GENDERS}", name="gender"),
        CheckConstraint("source IN ('family','office','state')", name="source"),
        CheckConstraint("(source = 'family') = (entered_by IS NULL)", name="entered_by"),
        CheckConstraint("(status = 'admitted') = (student_id IS NOT NULL)", name="admitted"),
        CheckConstraint("(status = 'waiting_list') = (waiting_position IS NOT NULL)", name="wait"),
        CheckConstraint(
            "scrubbed_at IS NOT NULL OR (full_name IS NOT NULL AND born_on IS NOT NULL"
            " AND gender IS NOT NULL)",
            name="details",
        ),
        Index("ix_applications_class", "organization_id", "round_class_id", "status"),
        Index("ix_applications_same", "organization_id", "born_on", "search_name"),
    )
    school_id: Mapped[UUID]
    campus_id: Mapped[UUID]
    round_class_id: Mapped[UUID]
    number: Mapped[str]
    full_name: Mapped[str | None]
    search_name: Mapped[str | None]
    born_on: Mapped[date | None]
    gender: Mapped[str | None]
    address: Mapped[str | None]
    mother_tongue: Mapped[str | None]
    nationality: Mapped[str | None]
    previous_school: Mapped[str | None]
    previous_class: Mapped[str | None]
    social_category: Mapped[str | None]
    notice_id: Mapped[UUID]
    consented_at: Mapped[datetime]
    source: Mapped[str]
    entered_by: Mapped[UUID | None]
    late_reason: Mapped[str | None]
    code_hash: Mapped[bytes | None]
    failed_tries: Mapped[int] = mapped_column(default=0, server_default="0")
    blocked_until: Mapped[datetime | None]
    status: Mapped[str] = mapped_column(default="received", server_default="received")
    waiting_position: Mapped[int | None]
    offer_last_day: Mapped[date | None]
    checked_at: Mapped[datetime | None]
    student_id: Mapped[UUID | None]
    admission_id: Mapped[UUID | None]  # the stay created for the student
    closed_at: Mapped[datetime | None]  # left the choice, for the deletion period
    scrubbed_at: Mapped[datetime | None]


def of_application(name: str) -> ForeignKeyConstraint:
    return linked(["application_id"], "applications", ["id"], name)


class ApplicantGuardian(Identified, Tenant, Base):
    __tablename__ = "applicant_guardians"
    __table_args__ = (
        UniqueConstraint("organization_id", "application_id", "position", name="uq_ag_position"),
        of_application("fk_ag_application"),
        CheckConstraint(f"relationship IN {RELATIONSHIPS}", name="relationship"),
        CheckConstraint("position BETWEEN 0 AND 3", name="position"),
    )
    application_id: Mapped[UUID]
    position: Mapped[int]
    full_name: Mapped[str]
    relationship: Mapped[str]
    phone: Mapped[str]
    email: Mapped[str | None]
    address: Mapped[str | None]
    occupation: Mapped[str | None]
    is_main: Mapped[bool]


class ApplicantDocument(Identified, Tenant, Base):
    __tablename__ = "applicant_documents"
    __table_args__ = (
        of_application("fk_ad_application"),
        tenant_fk("added_by", "users"),
        tenant_fk("checked_by", "users"),
        CheckConstraint(f"kind IN {DOCUMENT_KINDS}", name="kind"),
        Index("ix_applicant_documents", "organization_id", "application_id"),
    )
    application_id: Mapped[UUID]
    kind: Mapped[str]
    file_key: Mapped[str]
    media_type: Mapped[str]
    size: Mapped[int]
    added_by: Mapped[UUID | None]  # empty when the family added it
    added_at: Mapped[datetime] = mapped_column(server_default=func.now())
    checked_by: Mapped[UUID | None]
    checked_at: Mapped[datetime | None]


class DocumentRequest(Identified, Tenant, Base):
    __tablename__ = "document_requests"
    __table_args__ = (
        of_application("fk_dr_application"),
        tenant_fk("asked_by", "users"),
        CheckConstraint(f"kind IN {DOCUMENT_KINDS}", name="kind"),
    )
    application_id: Mapped[UUID]
    kind: Mapped[str]
    note: Mapped[str | None]
    asked_by: Mapped[UUID]
    asked_at: Mapped[datetime] = mapped_column(server_default=func.now())
    done_at: Mapped[datetime | None]


class CheckOverride(Identified, Tenant, Base):
    __tablename__ = "check_overrides"
    __table_args__ = (
        of_application("fk_co_application"),
        tenant_fk("by", "users"),
        CheckConstraint("check_name IN ('age','previous_class','documents')", name="check_name"),
    )
    application_id: Mapped[UUID]
    check_name: Mapped[str]
    reason: Mapped[str]
    by: Mapped[UUID]
    at: Mapped[datetime] = mapped_column(server_default=func.now())


class Decision(Identified, Tenant, Base):
    """Rows are only added. The newest says where an application stands."""

    __tablename__ = "decisions"
    __table_args__ = (
        of_application("fk_decisions_application"),
        tenant_fk("by", "users"),
        CheckConstraint(
            "kind IN ('offer','waiting','not_selected','accepted','declined','withdrawn')",
            name="kind",
        ),
        Index("ix_decisions_application", "organization_id", "application_id"),
    )
    application_id: Mapped[UUID]
    kind: Mapped[str]
    last_day: Mapped[date | None]
    position: Mapped[int | None]
    reason: Mapped[str | None]
    over_seats_reason: Mapped[str | None]
    by: Mapped[UUID | None]  # empty when the family answered
    at: Mapped[datetime] = mapped_column(server_default=func.now())


class Draw(Identified, Tenant, Base):
    __tablename__ = "draws"
    __table_args__ = (
        tenant_fk("round_class_id", "round_classes"),
        tenant_fk("by", "users"),
    )
    round_class_id: Mapped[UUID]
    participants: Mapped[list[str]] = mapped_column(JSONB)  # application numbers in the order drawn
    reason: Mapped[str | None]
    by: Mapped[UUID]
    at: Mapped[datetime] = mapped_column(server_default=func.now())


class SelectionStep(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "selection_steps"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        # `young` is always false, and refers to the class. A step of a young class cannot exist.
        ForeignKeyConstraint(
            ["organization_id", "round_class_id", "young"],
            ["round_classes.organization_id", "round_classes.id", "round_classes.young"],
            name="fk_steps_class",
        ),
        CheckConstraint("NOT young", name="no_screening"),
        CheckConstraint("kind IN ('test','interview')", name="kind"),
        CheckConstraint("places > 0", name="places"),
    )
    round_class_id: Mapped[UUID]
    young: Mapped[bool] = mapped_column(default=False, server_default="false")
    kind: Mapped[str]
    on: Mapped[date]
    starts_at: Mapped[str]
    place: Mapped[str]
    bring: Mapped[str | None]
    places: Mapped[int]


class StepPlace(Tenant, Versioned, Timestamps, Base):
    __tablename__ = "step_places"
    __table_args__ = (
        tenant_fk("step_id", "selection_steps"),
        of_application("fk_sp_application"),
        tenant_fk("recorded_by", "users"),
        CheckConstraint("marks IS NULL OR NOT absent", name="marks"),
    )
    step_id: Mapped[UUID] = mapped_column(primary_key=True)
    application_id: Mapped[UUID] = mapped_column(primary_key=True)
    marks: Mapped[int | None]  # hundredths
    remark: Mapped[str | None]
    absent: Mapped[bool] = mapped_column(default=False, server_default="false")
    recorded_by: Mapped[UUID | None]


class Enquiry(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "enquiries"
    __table_args__ = (
        linked(["school_id", "class_id"], "classes", ["school_id", "id"], "fk_enquiries_class"),
        tenant_fk("school_id", "schools"),
        tenant_fk("responsible_id", "users"),
        of_application("fk_enquiries_application"),
        CheckConstraint("status IN ('open','applied','closed')", name="status"),
        CheckConstraint(
            "source IN ('phone','visit','website','referral','advertisement','other')",
            name="source",
        ),
        CheckConstraint("(status = 'applied') = (application_id IS NOT NULL)", name="applied"),
        CheckConstraint("status <> 'closed' OR reason IS NOT NULL", name="closed"),
        Index("ix_enquiries_school", "organization_id", "school_id", "status"),
    )
    school_id: Mapped[UUID]
    contact_name: Mapped[str | None]
    phone: Mapped[str | None]
    child_name: Mapped[str | None]
    class_id: Mapped[UUID | None]
    source: Mapped[str]
    notes: Mapped[str | None]
    responsible_id: Mapped[UUID | None]
    next_on: Mapped[date | None]
    status: Mapped[str] = mapped_column(default="open", server_default="open")
    reason: Mapped[str | None]
    application_id: Mapped[UUID | None]
    closed_at: Mapped[datetime | None]


class ApplicantSession(Identified, Tenant, Base):
    __tablename__ = "applicant_sessions"
    __table_args__ = (
        of_application("fk_as_application"),
        UniqueConstraint("organization_id", "token_hash", name="uq_applicant_sessions_token"),
    )
    application_id: Mapped[UUID]
    token_hash: Mapped[bytes]
    last_used_at: Mapped[datetime]


class PublicRequest(Identified, Tenant, Base):
    """Counts the forms of the public pages, for limits. Deleted after a day."""

    __tablename__ = "public_requests"
    __table_args__ = (Index("ix_public_requests", "organization_id", "kind", "ip", "at"),)
    kind: Mapped[str]
    ip: Mapped[str]
    school_id: Mapped[UUID | None]
    at: Mapped[datetime]


ADD_ONLY = ("admission_notices", "check_overrides", "decisions", "draws")
TABLES = (
    "admission_settings",
    "admission_notices",
    "admission_rounds",
    "round_classes",
    "applications",
    "applicant_guardians",
    "applicant_documents",
    "document_requests",
    "check_overrides",
    "decisions",
    "draws",
    "selection_steps",
    "step_places",
    "enquiries",
    "applicant_sessions",
    "public_requests",
)
