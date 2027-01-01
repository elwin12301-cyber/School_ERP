"""Exams, marks and report cards (feature 006).

What was published can only be added to.
"""

from helpers import protect, run

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None

TABLES = """
CREATE TABLE exam_settings (
  school_id UUID NOT NULL,
  card JSONB NOT NULL,
  ranks BOOLEAN NOT NULL,
  areas_required BOOLEAN NOT NULL,
  remarks_required BOOLEAN NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_exam_settings PRIMARY KEY (school_id),
  CONSTRAINT fk_exam_settings_organization_id_school_id FOREIGN KEY(organization_id, school_id)
    REFERENCES schools (organization_id, id)
);
CREATE TABLE grading_scales (
  school_id UUID NOT NULL,
  name TEXT NOT NULL,
  kind TEXT NOT NULL,
  status TEXT NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_grading_scales PRIMARY KEY (id),
  CONSTRAINT uq_grading_scales_organization_id_school_id_id UNIQUE (organization_id, school_id, id),
  CONSTRAINT uq_grading_scales_name UNIQUE (organization_id, school_id, kind, name),
  CONSTRAINT fk_grading_scales_organization_id_school_id FOREIGN KEY(organization_id, school_id)
    REFERENCES schools (organization_id, id),
  CONSTRAINT ck_grading_scales_kind CHECK (kind IN ('scholastic','co_scholastic')),
  CONSTRAINT ck_grading_scales_status CHECK (status IN ('active','inactive'))
);
CREATE TABLE grade_bands (
  scale_id UUID NOT NULL,
  position INTEGER NOT NULL,
  school_id UUID NOT NULL,
  grade TEXT NOT NULL,
  from_percent INTEGER NOT NULL,
  description TEXT,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_grade_bands PRIMARY KEY (scale_id, position),
  CONSTRAINT fk_grade_bands_scale FOREIGN KEY(organization_id, school_id, scale_id) REFERENCES
    grading_scales (organization_id, school_id, id),
  CONSTRAINT uq_grade_bands_grade UNIQUE (organization_id, scale_id, grade),
  CONSTRAINT ck_grade_bands_from_percent CHECK (from_percent BETWEEN 0 AND 100)
);
CREATE TABLE co_scholastic_areas (
  school_id UUID NOT NULL,
  name TEXT NOT NULL,
  status TEXT NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_co_scholastic_areas PRIMARY KEY (id),
  CONSTRAINT uq_co_scholastic_areas_organization_id_school_id_id UNIQUE (organization_id,
    school_id, id),
  CONSTRAINT uq_co_scholastic_areas_name UNIQUE (organization_id, school_id, name),
  CONSTRAINT fk_co_scholastic_areas_organization_id_school_id FOREIGN KEY(organization_id,
    school_id) REFERENCES schools (organization_id, id),
  CONSTRAINT ck_co_scholastic_areas_status CHECK (status IN ('active','inactive'))
);
CREATE TABLE exams (
  school_id UUID NOT NULL,
  year_id UUID NOT NULL,
  term_id UUID,
  name TEXT NOT NULL,
  starts_on DATE NOT NULL,
  ends_on DATE NOT NULL,
  position INTEGER NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_exams PRIMARY KEY (id),
  CONSTRAINT uq_exams_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_exams_organization_id_year_id_id UNIQUE (organization_id, year_id, id),
  CONSTRAINT uq_exams_name UNIQUE (organization_id, year_id, name),
  CONSTRAINT fk_exams_year FOREIGN KEY(organization_id, school_id, year_id) REFERENCES
    academic_years (organization_id, school_id, id),
  CONSTRAINT fk_exams_organization_id_term_id FOREIGN KEY(organization_id, term_id) REFERENCES
    terms (organization_id, id),
  CONSTRAINT ck_exams_dates CHECK (ends_on >= starts_on)
);
CREATE TABLE assessment_plans (
  year_class_id UUID NOT NULL,
  school_id UUID NOT NULL,
  year_id UUID NOT NULL,
  scale_id UUID NOT NULL,
  area_scale_id UUID,
  pass_percent INTEGER NOT NULL,
  decimals INTEGER NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_assessment_plans PRIMARY KEY (year_class_id),
  CONSTRAINT uq_assessment_plans_organization_id_year_class_id UNIQUE (organization_id,
    year_class_id),
  CONSTRAINT uq_assessment_plans_organization_id_year_id_year_class_id UNIQUE (organization_id,
    year_id, year_class_id),
  CONSTRAINT uq_assessment_plans_organization_id_school_id_year_class_id UNIQUE (organization_id,
    school_id, year_class_id),
  CONSTRAINT fk_assessment_plans_year FOREIGN KEY(organization_id, school_id, year_id) REFERENCES
    academic_years (organization_id, school_id, id),
  CONSTRAINT fk_assessment_plans_class FOREIGN KEY(organization_id, school_id, year_class_id)
    REFERENCES year_classes (organization_id, school_id, id),
  CONSTRAINT fk_assessment_plans_scale FOREIGN KEY(organization_id, school_id, scale_id)
    REFERENCES grading_scales (organization_id, school_id, id),
  CONSTRAINT fk_assessment_plans_area_scale FOREIGN KEY(organization_id, school_id,
    area_scale_id) REFERENCES grading_scales (organization_id, school_id, id),
  CONSTRAINT ck_assessment_plans_pass_percent CHECK (pass_percent BETWEEN 0 AND 10000),
  CONSTRAINT ck_assessment_plans_decimals CHECK (decimals BETWEEN 0 AND 2)
);
CREATE TABLE plan_subjects (
  year_class_id UUID NOT NULL,
  class_subject_id UUID NOT NULL,
  position INTEGER NOT NULL,
  counted BOOLEAN NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_plan_subjects PRIMARY KEY (year_class_id, class_subject_id),
  CONSTRAINT fk_plan_subjects_subject FOREIGN KEY(organization_id, year_class_id,
    class_subject_id) REFERENCES class_subjects (organization_id, year_class_id, id),
  CONSTRAINT fk_plan_subjects_plan FOREIGN KEY(organization_id, year_class_id) REFERENCES
    assessment_plans (organization_id, year_class_id),
  CONSTRAINT uq_plan_subjects_organization_id_year_class_id_class_subject_id UNIQUE
    (organization_id, year_class_id, class_subject_id)
);
CREATE TABLE plan_exams (
  year_class_id UUID NOT NULL,
  exam_id UUID NOT NULL,
  year_id UUID NOT NULL,
  weight INTEGER NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_plan_exams PRIMARY KEY (year_class_id, exam_id),
  CONSTRAINT fk_plan_exams_exam FOREIGN KEY(organization_id, year_id, exam_id) REFERENCES exams
    (organization_id, year_id, id),
  CONSTRAINT fk_plan_exams_plan FOREIGN KEY(organization_id, year_id, year_class_id) REFERENCES
    assessment_plans (organization_id, year_id, year_class_id),
  CONSTRAINT uq_plan_exams_organization_id_year_class_id_exam_id UNIQUE (organization_id,
    year_class_id, exam_id),
  CONSTRAINT ck_plan_exams_weight CHECK (weight BETWEEN 0 AND 10000)
);
CREATE TABLE exam_parts (
  year_class_id UUID NOT NULL,
  exam_id UUID NOT NULL,
  class_subject_id UUID NOT NULL,
  name TEXT NOT NULL,
  maximum INTEGER NOT NULL,
  pass_mark INTEGER,
  position INTEGER NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_exam_parts PRIMARY KEY (id),
  CONSTRAINT uq_exam_parts_organization_id_exam_id_class_subject_id_id UNIQUE (organization_id,
    exam_id, class_subject_id, id),
  CONSTRAINT uq_exam_parts_name UNIQUE (organization_id, exam_id, class_subject_id, name),
  CONSTRAINT fk_exam_parts_exam FOREIGN KEY(organization_id, year_class_id, exam_id) REFERENCES
    plan_exams (organization_id, year_class_id, exam_id),
  CONSTRAINT fk_exam_parts_subject FOREIGN KEY(organization_id, year_class_id, class_subject_id)
    REFERENCES plan_subjects (organization_id, year_class_id, class_subject_id),
  CONSTRAINT ck_exam_parts_maximum CHECK (maximum > 0),
  CONSTRAINT ck_exam_parts_pass_mark CHECK (pass_mark BETWEEN 0 AND maximum)
);
CREATE TABLE plan_areas (
  year_class_id UUID NOT NULL,
  area_id UUID NOT NULL,
  school_id UUID NOT NULL,
  position INTEGER NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_plan_areas PRIMARY KEY (year_class_id, area_id),
  CONSTRAINT fk_plan_areas_plan FOREIGN KEY(organization_id, school_id, year_class_id) REFERENCES
    assessment_plans (organization_id, school_id, year_class_id),
  CONSTRAINT fk_plan_areas_area FOREIGN KEY(organization_id, school_id, area_id) REFERENCES
    co_scholastic_areas (organization_id, school_id, id)
);
CREATE TABLE exam_timetables (
  exam_id UUID NOT NULL,
  year_class_id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_exam_timetables PRIMARY KEY (exam_id, year_class_id),
  CONSTRAINT uq_exam_timetables_organization_id_exam_id_year_class_id UNIQUE (organization_id,
    exam_id, year_class_id),
  CONSTRAINT fk_exam_timetables_organization_id_exam_id FOREIGN KEY(organization_id, exam_id)
    REFERENCES exams (organization_id, id),
  CONSTRAINT fk_exam_timetables_organization_id_year_class_id FOREIGN KEY(organization_id,
    year_class_id) REFERENCES year_classes (organization_id, id)
);
CREATE TABLE exam_papers (
  exam_id UUID NOT NULL,
  year_class_id UUID NOT NULL,
  class_subject_id UUID NOT NULL,
  title TEXT,
  "on" DATE NOT NULL,
  starts_at TEXT NOT NULL,
  ends_at TEXT NOT NULL,
  room TEXT,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_exam_papers PRIMARY KEY (id),
  CONSTRAINT fk_exam_papers_timetable FOREIGN KEY(organization_id, exam_id, year_class_id)
    REFERENCES exam_timetables (organization_id, exam_id, year_class_id),
  CONSTRAINT fk_exam_papers_subject FOREIGN KEY(organization_id, year_class_id, class_subject_id)
    REFERENCES class_subjects (organization_id, year_class_id, id),
  CONSTRAINT ck_exam_papers_times CHECK (ends_at > starts_at)
);
CREATE TABLE mark_sheets (
  exam_id UUID NOT NULL,
  year_class_id UUID NOT NULL,
  section_id UUID NOT NULL,
  class_subject_id UUID NOT NULL,
  status TEXT NOT NULL,
  submitted_by UUID,
  submitted_at TIMESTAMP WITH TIME ZONE,
  return_note TEXT,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_mark_sheets PRIMARY KEY (id),
  CONSTRAINT uq_mark_sheets_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_mark_sheets_organization_id_exam_id_class_subject_id_id UNIQUE (organization_id,
    exam_id, class_subject_id, id),
  CONSTRAINT uq_mark_sheets_sheet UNIQUE (organization_id, exam_id, section_id, class_subject_id),
  CONSTRAINT fk_mark_sheets_organization_id_exam_id FOREIGN KEY(organization_id, exam_id)
    REFERENCES exams (organization_id, id),
  CONSTRAINT fk_mark_sheets_section FOREIGN KEY(organization_id, year_class_id, section_id)
    REFERENCES sections (organization_id, year_class_id, id),
  CONSTRAINT fk_mark_sheets_subject FOREIGN KEY(organization_id, year_class_id, class_subject_id)
    REFERENCES class_subjects (organization_id, year_class_id, id),
  CONSTRAINT fk_mark_sheets_organization_id_submitted_by FOREIGN KEY(organization_id,
    submitted_by) REFERENCES users (organization_id, id),
  CONSTRAINT ck_mark_sheets_status CHECK (status IN ('in_progress','submitted')),
  CONSTRAINT ck_mark_sheets_submitted CHECK (status <> 'submitted' OR submitted_by IS NOT NULL)
);
CREATE INDEX ix_mark_sheets_section ON mark_sheets (organization_id, section_id);
CREATE TABLE exam_marks (
  student_id UUID NOT NULL,
  exam_part_id UUID NOT NULL,
  exam_id UUID NOT NULL,
  class_subject_id UUID NOT NULL,
  mark_sheet_id UUID NOT NULL,
  state TEXT NOT NULL,
  value INTEGER,
  entered_by UUID NOT NULL,
  entered_at TIMESTAMP WITH TIME ZONE NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  CONSTRAINT pk_exam_marks PRIMARY KEY (student_id, exam_part_id),
  CONSTRAINT fk_exam_marks_organization_id_student_id FOREIGN KEY(organization_id, student_id)
    REFERENCES students (organization_id, id),
  CONSTRAINT fk_exam_marks_part FOREIGN KEY(organization_id, exam_id, class_subject_id,
    exam_part_id) REFERENCES exam_parts (organization_id, exam_id, class_subject_id, id),
  CONSTRAINT fk_exam_marks_sheet FOREIGN KEY(organization_id, exam_id, class_subject_id,
    mark_sheet_id) REFERENCES mark_sheets (organization_id, exam_id, class_subject_id, id),
  CONSTRAINT fk_exam_marks_organization_id_entered_by FOREIGN KEY(organization_id, entered_by)
    REFERENCES users (organization_id, id),
  CONSTRAINT ck_exam_marks_state CHECK (state IN ('mark','absent','exempt','empty')),
  CONSTRAINT ck_exam_marks_value CHECK ((state = 'mark') = (value IS NOT NULL) AND value >= 0)
);
CREATE INDEX ix_exam_marks_sheet ON exam_marks (organization_id, mark_sheet_id);
CREATE TABLE exam_mark_changes (
  mark_sheet_id UUID NOT NULL,
  student_id UUID,
  part TEXT,
  action TEXT NOT NULL,
  "old" TEXT,
  "new" TEXT,
  note TEXT,
  by UUID NOT NULL,
  at TIMESTAMP WITH TIME ZONE NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_exam_mark_changes PRIMARY KEY (id),
  CONSTRAINT fk_exam_mark_changes_organization_id_mark_sheet_id FOREIGN KEY(organization_id,
    mark_sheet_id) REFERENCES mark_sheets (organization_id, id),
  CONSTRAINT fk_exam_mark_changes_organization_id_student_id FOREIGN KEY(organization_id,
    student_id) REFERENCES students (organization_id, id),
  CONSTRAINT fk_exam_mark_changes_organization_id_by FOREIGN KEY(organization_id, by) REFERENCES
    users (organization_id, id),
  CONSTRAINT ck_exam_mark_changes_action CHECK (action IN
    ('entered','changed','submitted','returned','corrected'))
);
CREATE INDEX ix_exam_mark_changes_sheet ON exam_mark_changes (organization_id, mark_sheet_id);
CREATE TABLE extra_exam_students (
  exam_id UUID NOT NULL,
  student_id UUID NOT NULL,
  year_class_id UUID NOT NULL,
  section_id UUID NOT NULL,
  reason TEXT NOT NULL,
  added_by UUID NOT NULL,
  organization_id UUID NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_extra_exam_students PRIMARY KEY (exam_id, student_id),
  CONSTRAINT fk_extra_exam_students_organization_id_exam_id FOREIGN KEY(organization_id, exam_id)
    REFERENCES exams (organization_id, id),
  CONSTRAINT fk_extra_exam_students_organization_id_student_id FOREIGN KEY(organization_id,
    student_id) REFERENCES students (organization_id, id),
  CONSTRAINT fk_extra_exam_students_section FOREIGN KEY(organization_id, year_class_id,
    section_id) REFERENCES sections (organization_id, year_class_id, id),
  CONSTRAINT fk_extra_exam_students_organization_id_added_by FOREIGN KEY(organization_id,
    added_by) REFERENCES users (organization_id, id)
);
CREATE TABLE student_assessments (
  student_id UUID NOT NULL,
  year_class_id UUID NOT NULL,
  kind TEXT NOT NULL,
  period_id UUID NOT NULL,
  remark TEXT,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_student_assessments PRIMARY KEY (id),
  CONSTRAINT uq_student_assessments_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_student_assessments_period UNIQUE (organization_id, student_id, year_class_id,
    kind, period_id),
  CONSTRAINT fk_student_assessments_organization_id_student_id FOREIGN KEY(organization_id,
    student_id) REFERENCES students (organization_id, id),
  CONSTRAINT fk_student_assessments_organization_id_year_class_id FOREIGN KEY(organization_id,
    year_class_id) REFERENCES year_classes (organization_id, id),
  CONSTRAINT ck_student_assessments_kind CHECK (kind IN ('exam','term','year')),
  CONSTRAINT ck_student_assessments_remark CHECK (length(remark) <= 500)
);
CREATE TABLE area_grades (
  assessment_id UUID NOT NULL,
  area_id UUID NOT NULL,
  school_id UUID NOT NULL,
  grade TEXT NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_area_grades PRIMARY KEY (assessment_id, area_id),
  CONSTRAINT fk_area_grades_organization_id_assessment_id FOREIGN KEY(organization_id,
    assessment_id) REFERENCES student_assessments (organization_id, id),
  CONSTRAINT fk_area_grades_area FOREIGN KEY(organization_id, school_id, area_id) REFERENCES
    co_scholastic_areas (organization_id, school_id, id)
);
CREATE TABLE publications (
  school_id UUID NOT NULL,
  campus_id UUID NOT NULL,
  year_id UUID NOT NULL,
  year_class_id UUID NOT NULL,
  section_id UUID NOT NULL,
  kind TEXT NOT NULL,
  period_id UUID NOT NULL,
  exam_id UUID,
  term_id UUID,
  period_name TEXT NOT NULL,
  exam_ids UUID[] NOT NULL,
  scale_ids UUID[] NOT NULL,
  rules JSONB NOT NULL,
  published_by UUID NOT NULL,
  published_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_publications PRIMARY KEY (id),
  CONSTRAINT uq_publications_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_publications_organization_id_kind_period_id_id UNIQUE (organization_id, kind,
    period_id, id),
  CONSTRAINT fk_publications_campus FOREIGN KEY(organization_id, school_id, campus_id) REFERENCES
    campuses (organization_id, school_id, id),
  CONSTRAINT fk_publications_year FOREIGN KEY(organization_id, school_id, year_id) REFERENCES
    academic_years (organization_id, school_id, id),
  CONSTRAINT fk_publications_section FOREIGN KEY(organization_id, year_class_id, section_id)
    REFERENCES sections (organization_id, year_class_id, id),
  CONSTRAINT fk_publications_exam FOREIGN KEY(organization_id, year_id, exam_id) REFERENCES exams
    (organization_id, year_id, id),
  CONSTRAINT fk_publications_organization_id_term_id FOREIGN KEY(organization_id, term_id)
    REFERENCES terms (organization_id, id),
  CONSTRAINT fk_publications_organization_id_published_by FOREIGN KEY(organization_id,
    published_by) REFERENCES users (organization_id, id),
  CONSTRAINT ck_publications_period CHECK ((kind = 'exam' AND period_id = exam_id AND term_id IS
    NULL) OR (kind = 'term' AND period_id = term_id AND exam_id IS NULL)
    OR (kind = 'year' AND period_id = year_id AND exam_id IS NULL AND term_id IS NULL))
);
CREATE INDEX ix_publications_class ON publications (organization_id, year_class_id);
CREATE INDEX ix_publications_section ON publications (organization_id, section_id);
CREATE TABLE report_cards (
  publication_id UUID NOT NULL,
  student_id UUID NOT NULL,
  kind TEXT NOT NULL,
  period_id UUID NOT NULL,
  revision INTEGER NOT NULL,
  content JSONB NOT NULL,
  correction_id UUID,
  issued_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_report_cards PRIMARY KEY (id),
  CONSTRAINT uq_report_cards_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_report_cards_revision UNIQUE (organization_id, student_id, kind, period_id,
    revision),
  CONSTRAINT fk_report_cards_publication FOREIGN KEY(organization_id, kind, period_id,
    publication_id) REFERENCES publications (organization_id, kind, period_id, id),
  CONSTRAINT fk_report_cards_organization_id_student_id FOREIGN KEY(organization_id, student_id)
    REFERENCES students (organization_id, id),
  CONSTRAINT ck_report_cards_revision CHECK (revision >= 1),
  CONSTRAINT ck_report_cards_correction CHECK ((revision = 1) = (correction_id IS NULL))
);
CREATE INDEX ix_report_cards_publication ON report_cards (organization_id, publication_id);
CREATE TABLE result_corrections (
  report_card_id UUID NOT NULL,
  student_id UUID NOT NULL,
  school_id UUID NOT NULL,
  campus_id UUID NOT NULL,
  kind TEXT NOT NULL,
  target TEXT NOT NULL,
  subject TEXT,
  what TEXT NOT NULL,
  "old" TEXT,
  "new" TEXT,
  details JSONB NOT NULL,
  reason TEXT NOT NULL,
  status TEXT NOT NULL,
  asked_by UUID NOT NULL,
  decided_by UUID,
  decided_at TIMESTAMP WITH TIME ZONE,
  note TEXT,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_result_corrections PRIMARY KEY (id),
  CONSTRAINT uq_result_corrections_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT fk_result_corrections_organization_id_report_card_id FOREIGN KEY(organization_id,
    report_card_id) REFERENCES report_cards (organization_id, id),
  CONSTRAINT fk_result_corrections_organization_id_student_id FOREIGN KEY(organization_id,
    student_id) REFERENCES students (organization_id, id),
  CONSTRAINT fk_result_corrections_campus FOREIGN KEY(organization_id, school_id, campus_id)
    REFERENCES campuses (organization_id, school_id, id),
  CONSTRAINT fk_result_corrections_organization_id_asked_by FOREIGN KEY(organization_id,
    asked_by) REFERENCES users (organization_id, id),
  CONSTRAINT fk_result_corrections_organization_id_decided_by FOREIGN KEY(organization_id,
    decided_by) REFERENCES users (organization_id, id),
  CONSTRAINT ck_result_corrections_kind CHECK (kind IN ('mark','area_grade','remark')),
  CONSTRAINT ck_result_corrections_status CHECK (status IN
    ('waiting','approved','refused','withdrawn')),
  CONSTRAINT ck_result_corrections_second_person CHECK (decided_by <> asked_by),
  CONSTRAINT ck_result_corrections_decided CHECK (status NOT IN ('approved','refused') OR
    decided_by IS NOT NULL)
);
CREATE INDEX ix_result_corrections_school ON result_corrections (organization_id, school_id,
    status);
CREATE INDEX ix_result_corrections_student ON result_corrections (organization_id, student_id);
CREATE UNIQUE INDEX uq_result_corrections_waiting ON result_corrections (organization_id,
    student_id, target) WHERE status = 'waiting';
ALTER TABLE report_cards ADD CONSTRAINT fk_report_cards_correction
  FOREIGN KEY (organization_id, correction_id) REFERENCES result_corrections (organization_id, id);
"""


def upgrade() -> None:
    run(TABLES)
    for table in (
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
    ):
        protect(table, "SELECT, INSERT, UPDATE, DELETE")
    protect("result_corrections", "SELECT, INSERT, UPDATE")
    # What families received cannot be rewritten, not even by a mistake in the program (R6).
    for table in ("exam_mark_changes", "publications", "report_cards"):
        protect(table, "SELECT, INSERT")
