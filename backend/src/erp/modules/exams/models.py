"""Tables of data-model.md. Marks are whole numbers of hundredths.

Issued report cards can only be added to. Migration 0017 gives the application no right to change
or delete them.
"""

from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from erp.core.database import Base, Identified, Tenant, Timestamps, tenant_fk

PERIODS = "('exam','term','year')"
STATUS = "status IN ('active','inactive')"


def linked(columns: list[str], table: str, target: list[str], name: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["organization_id", *columns],
        [f"{table}.{c}" for c in ["organization_id", *target]],
        name=name,
    )


def in_school(column: str, table: str, name: str) -> ForeignKeyConstraint:
    return linked(["school_id", column], table, ["school_id", "id"], name)


class Versioned:
    version: Mapped[int] = mapped_column(default=1, server_default="1")


# Setup


class ExamSettings(Tenant, Versioned, Timestamps, Base):
    __tablename__ = "exam_settings"
    __table_args__ = (tenant_fk("school_id", "schools"),)
    school_id: Mapped[UUID] = mapped_column(primary_key=True)
    card: Mapped[dict[str, Any]]
    ranks: Mapped[bool]
    areas_required: Mapped[bool]
    remarks_required: Mapped[bool]


class GradingScale(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "grading_scales"
    __table_args__ = (
        UniqueConstraint("organization_id", "school_id", "id"),
        UniqueConstraint(
            "organization_id", "school_id", "kind", "name", name="uq_grading_scales_name"
        ),
        tenant_fk("school_id", "schools"),
        CheckConstraint("kind IN ('scholastic','co_scholastic')", name="kind"),
        CheckConstraint(STATUS, name="status"),
    )
    school_id: Mapped[UUID]
    name: Mapped[str]
    kind: Mapped[str]
    status: Mapped[str] = mapped_column(default="active")


class GradeBand(Tenant, Base):
    __tablename__ = "grade_bands"
    __table_args__ = (
        in_school("scale_id", "grading_scales", "fk_grade_bands_scale"),
        UniqueConstraint("organization_id", "scale_id", "grade", name="uq_grade_bands_grade"),
        CheckConstraint("from_percent BETWEEN 0 AND 100", name="from_percent"),
    )
    scale_id: Mapped[UUID] = mapped_column(primary_key=True)
    position: Mapped[int] = mapped_column(primary_key=True)
    school_id: Mapped[UUID]
    grade: Mapped[str]
    from_percent: Mapped[int]
    description: Mapped[str | None]


class CoScholasticArea(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "co_scholastic_areas"
    __table_args__ = (
        UniqueConstraint("organization_id", "school_id", "id"),
        UniqueConstraint(
            "organization_id", "school_id", "name", name="uq_co_scholastic_areas_name"
        ),
        tenant_fk("school_id", "schools"),
        CheckConstraint(STATUS, name="status"),
    )
    school_id: Mapped[UUID]
    name: Mapped[str]
    status: Mapped[str] = mapped_column(default="active")


class Exam(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "exams"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "year_id", "id"),
        UniqueConstraint("organization_id", "year_id", "name", name="uq_exams_name"),
        in_school("year_id", "academic_years", "fk_exams_year"),
        tenant_fk("term_id", "terms"),
        CheckConstraint("ends_on >= starts_on", name="dates"),
    )
    school_id: Mapped[UUID]
    year_id: Mapped[UUID]
    term_id: Mapped[UUID | None]
    name: Mapped[str]
    starts_on: Mapped[date]
    ends_on: Mapped[date]
    position: Mapped[int]


class AssessmentPlan(Tenant, Versioned, Timestamps, Base):
    """What one class is marked on in one year."""

    __tablename__ = "assessment_plans"
    __table_args__ = (
        UniqueConstraint("organization_id", "year_class_id"),
        UniqueConstraint("organization_id", "year_id", "year_class_id"),
        UniqueConstraint("organization_id", "school_id", "year_class_id"),
        in_school("year_id", "academic_years", "fk_assessment_plans_year"),
        in_school("year_class_id", "year_classes", "fk_assessment_plans_class"),
        in_school("scale_id", "grading_scales", "fk_assessment_plans_scale"),
        in_school("area_scale_id", "grading_scales", "fk_assessment_plans_area_scale"),
        CheckConstraint("pass_percent BETWEEN 0 AND 10000", name="pass_percent"),
        CheckConstraint("decimals BETWEEN 0 AND 2", name="decimals"),
    )
    year_class_id: Mapped[UUID] = mapped_column(primary_key=True)
    school_id: Mapped[UUID]
    year_id: Mapped[UUID]
    scale_id: Mapped[UUID]
    area_scale_id: Mapped[UUID | None]
    pass_percent: Mapped[int]  # hundredths of a percent
    decimals: Mapped[int]


class PlanSubject(Tenant, Base):
    __tablename__ = "plan_subjects"
    __table_args__ = (
        linked(
            ["year_class_id", "class_subject_id"],
            "class_subjects",
            ["year_class_id", "id"],
            "fk_plan_subjects_subject",
        ),
        linked(["year_class_id"], "assessment_plans", ["year_class_id"], "fk_plan_subjects_plan"),
        UniqueConstraint("organization_id", "year_class_id", "class_subject_id"),
    )
    year_class_id: Mapped[UUID] = mapped_column(primary_key=True)
    class_subject_id: Mapped[UUID] = mapped_column(primary_key=True)
    position: Mapped[int]
    counted: Mapped[bool]


class PlanExam(Tenant, Base):
    __tablename__ = "plan_exams"
    __table_args__ = (
        linked(["year_id", "exam_id"], "exams", ["year_id", "id"], "fk_plan_exams_exam"),
        linked(
            ["year_id", "year_class_id"],
            "assessment_plans",
            ["year_id", "year_class_id"],
            "fk_plan_exams_plan",
        ),
        UniqueConstraint("organization_id", "year_class_id", "exam_id"),
        CheckConstraint("weight BETWEEN 0 AND 10000", name="weight"),
    )
    year_class_id: Mapped[UUID] = mapped_column(primary_key=True)
    exam_id: Mapped[UUID] = mapped_column(primary_key=True)
    year_id: Mapped[UUID]
    weight: Mapped[int]  # hundredths of a percent of the year


class ExamPart(Identified, Tenant, Timestamps, Base):
    """One separately marked piece of a subject, such as theory or practical."""

    __tablename__ = "exam_parts"
    __table_args__ = (
        UniqueConstraint("organization_id", "exam_id", "class_subject_id", "id"),
        UniqueConstraint(
            "organization_id", "exam_id", "class_subject_id", "name", name="uq_exam_parts_name"
        ),
        linked(
            ["year_class_id", "exam_id"],
            "plan_exams",
            ["year_class_id", "exam_id"],
            "fk_exam_parts_exam",
        ),
        linked(
            ["year_class_id", "class_subject_id"],
            "plan_subjects",
            ["year_class_id", "class_subject_id"],
            "fk_exam_parts_subject",
        ),
        CheckConstraint("maximum > 0", name="maximum"),
        CheckConstraint("pass_mark BETWEEN 0 AND maximum", name="pass_mark"),
    )
    year_class_id: Mapped[UUID]
    exam_id: Mapped[UUID]
    class_subject_id: Mapped[UUID]
    name: Mapped[str]
    maximum: Mapped[int]
    pass_mark: Mapped[int | None]
    position: Mapped[int]


class PlanArea(Tenant, Base):
    __tablename__ = "plan_areas"
    __table_args__ = (
        linked(
            ["school_id", "year_class_id"],
            "assessment_plans",
            ["school_id", "year_class_id"],
            "fk_plan_areas_plan",
        ),
        in_school("area_id", "co_scholastic_areas", "fk_plan_areas_area"),
    )
    year_class_id: Mapped[UUID] = mapped_column(primary_key=True)
    area_id: Mapped[UUID] = mapped_column(primary_key=True)
    school_id: Mapped[UUID]
    position: Mapped[int]


class ExamPapers(Tenant, Versioned, Timestamps, Base):
    """The version of one class's part of a timetable."""

    __tablename__ = "exam_timetables"
    __table_args__ = (
        UniqueConstraint("organization_id", "exam_id", "year_class_id"),
        tenant_fk("exam_id", "exams"),
        tenant_fk("year_class_id", "year_classes"),
    )
    exam_id: Mapped[UUID] = mapped_column(primary_key=True)
    year_class_id: Mapped[UUID] = mapped_column(primary_key=True)


class ExamPaper(Identified, Tenant, Base):
    __tablename__ = "exam_papers"
    __table_args__ = (
        linked(
            ["exam_id", "year_class_id"],
            "exam_timetables",
            ["exam_id", "year_class_id"],
            "fk_exam_papers_timetable",
        ),
        linked(
            ["year_class_id", "class_subject_id"],
            "class_subjects",
            ["year_class_id", "id"],
            "fk_exam_papers_subject",
        ),
        CheckConstraint("ends_at > starts_at", name="times"),
    )
    exam_id: Mapped[UUID]
    year_class_id: Mapped[UUID]
    class_subject_id: Mapped[UUID]
    title: Mapped[str | None]
    on: Mapped[date]
    starts_at: Mapped[str]
    ends_at: Mapped[str]
    room: Mapped[str | None]


# Marks


class MarkSheet(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "mark_sheets"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "exam_id", "class_subject_id", "id"),
        UniqueConstraint(
            "organization_id",
            "exam_id",
            "section_id",
            "class_subject_id",
            name="uq_mark_sheets_sheet",
        ),
        Index("ix_mark_sheets_section", "organization_id", "section_id"),
        tenant_fk("exam_id", "exams"),
        linked(
            ["year_class_id", "section_id"],
            "sections",
            ["year_class_id", "id"],
            "fk_mark_sheets_section",
        ),
        linked(
            ["year_class_id", "class_subject_id"],
            "class_subjects",
            ["year_class_id", "id"],
            "fk_mark_sheets_subject",
        ),
        tenant_fk("submitted_by", "users"),
        CheckConstraint("status IN ('in_progress','submitted')", name="status"),
        CheckConstraint("status <> 'submitted' OR submitted_by IS NOT NULL", name="submitted"),
    )
    exam_id: Mapped[UUID]
    year_class_id: Mapped[UUID]
    section_id: Mapped[UUID]
    class_subject_id: Mapped[UUID]
    status: Mapped[str] = mapped_column(default="in_progress")
    submitted_by: Mapped[UUID | None]
    submitted_at: Mapped[datetime | None]
    return_note: Mapped[str | None]


class ExamMark(Tenant, Versioned, Base):
    __tablename__ = "exam_marks"
    __table_args__ = (
        Index("ix_exam_marks_sheet", "organization_id", "mark_sheet_id"),
        tenant_fk("student_id", "students"),
        linked(
            ["exam_id", "class_subject_id", "exam_part_id"],
            "exam_parts",
            ["exam_id", "class_subject_id", "id"],
            "fk_exam_marks_part",
        ),
        linked(
            ["exam_id", "class_subject_id", "mark_sheet_id"],
            "mark_sheets",
            ["exam_id", "class_subject_id", "id"],
            "fk_exam_marks_sheet",
        ),
        tenant_fk("entered_by", "users"),
        CheckConstraint("state IN ('mark','absent','exempt','empty')", name="state"),
        CheckConstraint("(state = 'mark') = (value IS NOT NULL) AND value >= 0", name="value"),
    )
    student_id: Mapped[UUID] = mapped_column(primary_key=True)
    exam_part_id: Mapped[UUID] = mapped_column(primary_key=True)
    exam_id: Mapped[UUID]
    class_subject_id: Mapped[UUID]
    mark_sheet_id: Mapped[UUID]
    state: Mapped[str]
    value: Mapped[int | None]
    entered_by: Mapped[UUID]
    entered_at: Mapped[datetime]


class MarkChange(Identified, Tenant, Base):
    """What happened to a sheet and its marks."""

    __tablename__ = "exam_mark_changes"
    __table_args__ = (
        Index("ix_exam_mark_changes_sheet", "organization_id", "mark_sheet_id"),
        tenant_fk("mark_sheet_id", "mark_sheets"),
        tenant_fk("student_id", "students"),
        tenant_fk("by", "users"),
        CheckConstraint(
            "action IN ('entered','changed','submitted','returned','corrected')", name="action"
        ),
    )
    mark_sheet_id: Mapped[UUID]
    student_id: Mapped[UUID | None]
    part: Mapped[str | None]
    action: Mapped[str]
    old: Mapped[str | None]
    new: Mapped[str | None]
    note: Mapped[str | None]
    by: Mapped[UUID]
    at: Mapped[datetime]


class ExtraExamStudent(Tenant, Timestamps, Base):
    """A student who was not in the section, but has marks for the exam (research R5)."""

    __tablename__ = "extra_exam_students"
    __table_args__ = (
        tenant_fk("exam_id", "exams"),
        tenant_fk("student_id", "students"),
        linked(
            ["year_class_id", "section_id"],
            "sections",
            ["year_class_id", "id"],
            "fk_extra_exam_students_section",
        ),
        tenant_fk("added_by", "users"),
    )
    exam_id: Mapped[UUID] = mapped_column(primary_key=True)
    student_id: Mapped[UUID] = mapped_column(primary_key=True)
    year_class_id: Mapped[UUID]
    section_id: Mapped[UUID]
    reason: Mapped[str]
    added_by: Mapped[UUID]


class StudentAssessment(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "student_assessments"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint(
            "organization_id",
            "student_id",
            "year_class_id",
            "kind",
            "period_id",
            name="uq_student_assessments_period",
        ),
        tenant_fk("student_id", "students"),
        tenant_fk("year_class_id", "year_classes"),
        CheckConstraint(f"kind IN {PERIODS}", name="kind"),
        CheckConstraint("length(remark) <= 500", name="remark"),
    )
    student_id: Mapped[UUID]
    year_class_id: Mapped[UUID]
    kind: Mapped[str]
    period_id: Mapped[UUID]
    remark: Mapped[str | None]


class AreaGrade(Tenant, Base):
    __tablename__ = "area_grades"
    __table_args__ = (
        tenant_fk("assessment_id", "student_assessments"),
        in_school("area_id", "co_scholastic_areas", "fk_area_grades_area"),
    )
    assessment_id: Mapped[UUID] = mapped_column(primary_key=True)
    area_id: Mapped[UUID] = mapped_column(primary_key=True)
    school_id: Mapped[UUID]
    grade: Mapped[str]


# Published results: rows are only added


class Publication(Identified, Tenant, Base):
    __tablename__ = "publications"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "kind", "period_id", "id"),
        Index("ix_publications_section", "organization_id", "section_id"),
        Index("ix_publications_class", "organization_id", "year_class_id"),
        in_school("campus_id", "campuses", "fk_publications_campus"),
        in_school("year_id", "academic_years", "fk_publications_year"),
        linked(
            ["year_class_id", "section_id"],
            "sections",
            ["year_class_id", "id"],
            "fk_publications_section",
        ),
        linked(["year_id", "exam_id"], "exams", ["year_id", "id"], "fk_publications_exam"),
        tenant_fk("term_id", "terms"),
        tenant_fk("published_by", "users"),
        CheckConstraint(
            "(kind = 'exam' AND period_id = exam_id AND term_id IS NULL)"
            " OR (kind = 'term' AND period_id = term_id AND exam_id IS NULL)"
            " OR (kind = 'year' AND period_id = year_id AND exam_id IS NULL AND term_id IS NULL)",
            name="period",
        ),
    )
    school_id: Mapped[UUID]
    campus_id: Mapped[UUID]
    year_id: Mapped[UUID]
    year_class_id: Mapped[UUID]
    section_id: Mapped[UUID]
    kind: Mapped[str]
    period_id: Mapped[UUID]
    exam_id: Mapped[UUID | None]
    term_id: Mapped[UUID | None]
    period_name: Mapped[str]
    exam_ids: Mapped[list[UUID]] = mapped_column(ARRAY(Uuid))
    scale_ids: Mapped[list[UUID]] = mapped_column(ARRAY(Uuid))
    rules: Mapped[dict[str, Any]]  # everything the calculation used
    published_by: Mapped[UUID]
    published_at: Mapped[datetime] = mapped_column(server_default=func.now())


class ReportCard(Identified, Tenant, Base):
    __tablename__ = "report_cards"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint(
            "organization_id",
            "student_id",
            "kind",
            "period_id",
            "revision",
            name="uq_report_cards_revision",
        ),
        Index("ix_report_cards_publication", "organization_id", "publication_id"),
        linked(
            ["kind", "period_id", "publication_id"],
            "publications",
            ["kind", "period_id", "id"],
            "fk_report_cards_publication",
        ),
        tenant_fk("student_id", "students"),
        # Corrections refer to report cards as well, so one of the two references is added last.
        ForeignKeyConstraint(
            ["organization_id", "correction_id"],
            ["result_corrections.organization_id", "result_corrections.id"],
            name="fk_report_cards_correction",
            use_alter=True,
        ),
        CheckConstraint("revision >= 1", name="revision"),
        CheckConstraint("(revision = 1) = (correction_id IS NULL)", name="correction"),
    )
    publication_id: Mapped[UUID]
    student_id: Mapped[UUID]
    kind: Mapped[str]
    period_id: Mapped[UUID]
    revision: Mapped[int]
    content: Mapped[dict[str, Any]]
    correction_id: Mapped[UUID | None]
    issued_at: Mapped[datetime] = mapped_column(server_default=func.now())


class ResultCorrection(Identified, Tenant, Versioned, Timestamps, Base):
    __tablename__ = "result_corrections"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        Index("ix_result_corrections_school", "organization_id", "school_id", "status"),
        Index("ix_result_corrections_student", "organization_id", "student_id"),
        Index(
            "uq_result_corrections_waiting",
            "organization_id",
            "student_id",
            "target",
            unique=True,
            postgresql_where=text("status = 'waiting'"),
        ),
        tenant_fk("report_card_id", "report_cards"),
        tenant_fk("student_id", "students"),
        in_school("campus_id", "campuses", "fk_result_corrections_campus"),
        tenant_fk("asked_by", "users"),
        tenant_fk("decided_by", "users"),
        CheckConstraint("kind IN ('mark','area_grade','remark')", name="kind"),
        CheckConstraint("status IN ('waiting','approved','refused','withdrawn')", name="status"),
        CheckConstraint("decided_by <> asked_by", name="second_person"),
        CheckConstraint(
            "status NOT IN ('approved','refused') OR decided_by IS NOT NULL", name="decided"
        ),
    )
    report_card_id: Mapped[UUID]
    student_id: Mapped[UUID]
    school_id: Mapped[UUID]
    campus_id: Mapped[UUID]
    kind: Mapped[str]
    target: Mapped[str]  # what is corrected, such as "mark:<part>"
    subject: Mapped[str | None]
    what: Mapped[str]
    old: Mapped[str | None]
    new: Mapped[str | None]
    details: Mapped[dict[str, Any]]
    reason: Mapped[str]
    status: Mapped[str] = mapped_column(default="waiting")
    asked_by: Mapped[UUID]
    decided_by: Mapped[UUID | None]
    decided_at: Mapped[datetime | None]
    note: Mapped[str | None]


class ResultRelease(Tenant, Versioned, Timestamps, Base):
    """From when families see a publication. Without a row, or without a time, at once."""

    __tablename__ = "result_releases"
    __table_args__ = (
        tenant_fk("publication_id", "publications"),
        tenant_fk("set_by", "users"),
    )
    publication_id: Mapped[UUID] = mapped_column(primary_key=True)
    release_at: Mapped[datetime | None]
    set_by: Mapped[UUID]


ADD_ONLY = ("exam_mark_changes", "publications", "report_cards")
TABLES = (
    "exam_settings",
    "grading_scales",
    "grade_bands",
    "co_scholastic_areas",
    "exams",
    "assessment_plans",
    "plan_subjects",
    "plan_exams",
    "exam_parts",
    "plan_areas",
    "exam_timetables",
    "exam_papers",
    "mark_sheets",
    "exam_marks",
    "extra_exam_students",
    "student_assessments",
    "area_grades",
    "result_corrections",
    "result_releases",
    *ADD_ONLY,
)
