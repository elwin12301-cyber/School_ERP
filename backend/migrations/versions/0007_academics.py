"""Academic years, boards, classes, subjects, sections and teacher assignments."""

from helpers import protect, run

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

TABLES = """
CREATE EXTENSION IF NOT EXISTS btree_gist;
CREATE TABLE academic_years (
  school_id UUID NOT NULL,
  name TEXT NOT NULL,
  starts_on DATE NOT NULL,
  ends_on DATE NOT NULL,
  status TEXT DEFAULT 'planned' NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_academic_years PRIMARY KEY (id),
  CONSTRAINT uq_academic_years_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_academic_years_organization_id_school_id_id
    UNIQUE (organization_id, school_id, id),
  CONSTRAINT uq_academic_years_name UNIQUE (organization_id, school_id, name),
  CONSTRAINT fk_academic_years_organization_id_school_id
    FOREIGN KEY (organization_id, school_id)
    REFERENCES schools (organization_id, id),
  CONSTRAINT ck_academic_years_status CHECK (status IN ('planned','current','closed','reopened')),
  CONSTRAINT ck_academic_years_dates CHECK (ends_on > starts_on)
);
CREATE UNIQUE INDEX uq_academic_years_current ON academic_years
  (organization_id, school_id) WHERE status = 'current';
CREATE TABLE terms (
  year_id UUID NOT NULL,
  name TEXT NOT NULL,
  starts_on DATE NOT NULL,
  ends_on DATE NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_terms PRIMARY KEY (id),
  CONSTRAINT uq_terms_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_terms_name UNIQUE (organization_id, year_id, name) DEFERRABLE INITIALLY DEFERRED,
  CONSTRAINT fk_terms_organization_id_year_id
    FOREIGN KEY (organization_id, year_id)
    REFERENCES academic_years (organization_id, id),
  CONSTRAINT ck_terms_dates CHECK (ends_on > starts_on)
);
CREATE TABLE school_boards (
  school_id UUID NOT NULL,
  name TEXT NOT NULL,
  board_key TEXT,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_school_boards PRIMARY KEY (id),
  CONSTRAINT uq_school_boards_organization_id_school_id_id UNIQUE (organization_id, school_id, id),
  CONSTRAINT uq_school_boards_name UNIQUE (organization_id, school_id, name),
  CONSTRAINT fk_school_boards_organization_id_school_id
    FOREIGN KEY (organization_id, school_id)
    REFERENCES schools (organization_id, id)
);
CREATE TABLE classes (
  school_id UUID NOT NULL,
  board_id UUID NOT NULL,
  name TEXT NOT NULL,
  position INTEGER NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  status TEXT DEFAULT 'active' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_classes PRIMARY KEY (id),
  CONSTRAINT uq_classes_organization_id_school_id_id UNIQUE (organization_id, school_id, id),
  CONSTRAINT uq_classes_name UNIQUE (organization_id, school_id, board_id, name),
  CONSTRAINT fk_classes_organization_id_school_id_board_id
    FOREIGN KEY (organization_id, school_id, board_id)
    REFERENCES school_boards (organization_id, school_id, id),
  CONSTRAINT ck_classes_status CHECK (status IN ('active','inactive'))
);
CREATE TABLE subjects (
  school_id UUID NOT NULL,
  name TEXT NOT NULL,
  code TEXT,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  status TEXT DEFAULT 'active' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_subjects PRIMARY KEY (id),
  CONSTRAINT uq_subjects_organization_id_school_id_id UNIQUE (organization_id, school_id, id),
  CONSTRAINT uq_subjects_name UNIQUE (organization_id, school_id, name),
  CONSTRAINT uq_subjects_code UNIQUE (organization_id, school_id, code),
  CONSTRAINT fk_subjects_organization_id_school_id
    FOREIGN KEY (organization_id, school_id)
    REFERENCES schools (organization_id, id),
  CONSTRAINT ck_subjects_status CHECK (status IN ('active','inactive'))
);
CREATE TABLE year_classes (
  school_id UUID NOT NULL,
  year_id UUID NOT NULL,
  class_id UUID NOT NULL,
  class_name TEXT NOT NULL,
  board_name TEXT NOT NULL,
  position INTEGER NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_year_classes PRIMARY KEY (id),
  CONSTRAINT uq_year_classes_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_year_classes_organization_id_school_id_id UNIQUE (organization_id, school_id, id),
  CONSTRAINT uq_year_classes_class UNIQUE (organization_id, year_id, class_id),
  CONSTRAINT fk_year_classes_organization_id_school_id_year_id
    FOREIGN KEY (organization_id, school_id, year_id)
    REFERENCES academic_years (organization_id, school_id, id),
  CONSTRAINT fk_year_classes_organization_id_school_id_class_id
    FOREIGN KEY (organization_id, school_id, class_id)
    REFERENCES classes (organization_id, school_id, id)
);
CREATE TABLE class_subjects (
  school_id UUID NOT NULL,
  year_class_id UUID NOT NULL,
  subject_id UUID NOT NULL,
  subject_name TEXT NOT NULL,
  subject_code TEXT,
  requirement TEXT NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  status TEXT DEFAULT 'active' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_class_subjects PRIMARY KEY (id),
  CONSTRAINT uq_class_subjects_organization_id_year_class_id_id
    UNIQUE (organization_id, year_class_id, id),
  CONSTRAINT uq_class_subjects_subject UNIQUE (organization_id, year_class_id, subject_id),
  CONSTRAINT fk_class_subjects_organization_id_school_id_year_class_id
    FOREIGN KEY (organization_id, school_id, year_class_id)
    REFERENCES year_classes (organization_id, school_id, id),
  CONSTRAINT fk_class_subjects_organization_id_school_id_subject_id
    FOREIGN KEY (organization_id, school_id, subject_id)
    REFERENCES subjects (organization_id, school_id, id),
  CONSTRAINT ck_class_subjects_requirement CHECK (requirement IN ('compulsory','optional')),
  CONSTRAINT ck_class_subjects_status CHECK (status IN ('active','inactive'))
);
CREATE TABLE subject_combinations (
  year_class_id UUID NOT NULL,
  name TEXT NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  status TEXT DEFAULT 'active' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_subject_combinations PRIMARY KEY (id),
  CONSTRAINT uq_subject_combinations_organization_id_year_class_id_id
    UNIQUE (organization_id, year_class_id, id),
  CONSTRAINT uq_subject_combinations_name UNIQUE (organization_id, year_class_id, name),
  CONSTRAINT fk_subject_combinations_organization_id_year_class_id
    FOREIGN KEY (organization_id, year_class_id)
    REFERENCES year_classes (organization_id, id),
  CONSTRAINT ck_subject_combinations_status CHECK (status IN ('active','inactive'))
);
CREATE TABLE combination_subjects (
  organization_id UUID NOT NULL,
  combination_id UUID NOT NULL,
  class_subject_id UUID NOT NULL,
  year_class_id UUID NOT NULL,
  CONSTRAINT pk_combination_subjects
    PRIMARY KEY (organization_id, combination_id, class_subject_id),
  CONSTRAINT fk_combination_subjects_organization_id_year_class_id_c_35c3
    FOREIGN KEY (organization_id, year_class_id, combination_id)
    REFERENCES subject_combinations (organization_id, year_class_id, id),
  CONSTRAINT fk_combination_subjects_organization_id_year_class_id_c_cd93
    FOREIGN KEY (organization_id, year_class_id, class_subject_id)
    REFERENCES class_subjects (organization_id, year_class_id, id)
);
CREATE TABLE sections (
  school_id UUID NOT NULL,
  year_class_id UUID NOT NULL,
  campus_id UUID NOT NULL,
  name TEXT,
  capacity INTEGER,
  medium TEXT,
  room TEXT,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  status TEXT DEFAULT 'active' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_sections PRIMARY KEY (id),
  CONSTRAINT uq_sections_organization_id_year_class_id_id
    UNIQUE (organization_id, year_class_id, id),
  CONSTRAINT uq_sections_name
    UNIQUE NULLS NOT DISTINCT (organization_id, year_class_id, campus_id, name),
  CONSTRAINT fk_sections_organization_id_school_id_year_class_id
    FOREIGN KEY (organization_id, school_id, year_class_id)
    REFERENCES year_classes (organization_id, school_id, id),
  CONSTRAINT fk_sections_organization_id_school_id_campus_id
    FOREIGN KEY (organization_id, school_id, campus_id)
    REFERENCES campuses (organization_id, school_id, id),
  CONSTRAINT ck_sections_capacity CHECK (capacity BETWEEN 1 AND 500),
  CONSTRAINT ck_sections_status CHECK (status IN ('active','inactive'))
);
CREATE TABLE teacher_assignments (
  year_class_id UUID NOT NULL,
  section_id UUID NOT NULL,
  user_id UUID NOT NULL,
  class_subject_id UUID,
  starts_on DATE NOT NULL,
  ends_on DATE,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_teacher_assignments PRIMARY KEY (id),
  CONSTRAINT fk_teacher_assignments_organization_id_year_class_id_section_id
    FOREIGN KEY (organization_id, year_class_id, section_id)
    REFERENCES sections (organization_id, year_class_id, id),
  CONSTRAINT fk_teacher_assignments_organization_id_year_class_id_cl_62e5
    FOREIGN KEY (organization_id, year_class_id, class_subject_id)
    REFERENCES class_subjects (organization_id, year_class_id, id),
  CONSTRAINT fk_teacher_assignments_organization_id_user_id
    FOREIGN KEY (organization_id, user_id)
    REFERENCES users (organization_id, id),
  CONSTRAINT ck_teacher_assignments_dates CHECK (ends_on >= starts_on)
);
CREATE INDEX ix_teacher_assignments_section ON teacher_assignments (organization_id, section_id);
CREATE INDEX ix_teacher_assignments_user ON teacher_assignments (organization_id, user_id);
"""

# No two rows with the same key may cover the same day (research R3).
OVERLAPS = """
ALTER TABLE academic_years ADD CONSTRAINT ex_academic_years_dates EXCLUDE USING gist
  (organization_id WITH =, school_id WITH =, daterange(starts_on, ends_on, '[]') WITH &&);
ALTER TABLE terms ADD CONSTRAINT ex_terms_dates EXCLUDE USING gist
  (organization_id WITH =, year_id WITH =, daterange(starts_on, ends_on, '[]') WITH &&)
  DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE teacher_assignments ADD CONSTRAINT ex_teacher_assignments_class EXCLUDE USING gist
  (organization_id WITH =, section_id WITH =, daterange(starts_on, ends_on, '[]') WITH &&)
  WHERE (class_subject_id IS NULL);
ALTER TABLE teacher_assignments ADD CONSTRAINT ex_teacher_assignments_subject EXCLUDE USING gist
  (organization_id WITH =, section_id WITH =, class_subject_id WITH =, user_id WITH =,
   daterange(starts_on, ends_on, '[]') WITH &&)
  WHERE (class_subject_id IS NOT NULL);
"""

PROTECTED = (
    "academic_years",
    "terms",
    "school_boards",
    "classes",
    "subjects",
    "year_classes",
    "class_subjects",
    "subject_combinations",
    "combination_subjects",
    "sections",
    "teacher_assignments",
)


def upgrade() -> None:
    run(TABLES)
    run(OVERLAPS)
    for table in PROTECTED:
        protect(table, "SELECT, INSERT, UPDATE, DELETE")
