"""Students, guardians, admissions, places in classes, documents, consents and imports."""

from helpers import protect, run

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

TABLES = """
CREATE TABLE students (
  full_name TEXT NOT NULL,
  search_name TEXT NOT NULL,
  born_on DATE NOT NULL,
  gender TEXT NOT NULL,
  address TEXT,
  mother_tongue TEXT,
  nationality TEXT,
  previous_school TEXT,
  photo_file_key TEXT,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_students PRIMARY KEY (id),
  CONSTRAINT uq_students_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT ck_students_gender CHECK (gender IN ('female','male','other','not_stated'))
);
CREATE INDEX ix_students_name ON students (organization_id, search_name);
CREATE INDEX ix_students_same ON students (organization_id, born_on, search_name);
CREATE TABLE student_restricted_details (
  student_id UUID NOT NULL,
  contact_note TEXT,
  pen TEXT,
  apaar_id TEXT,
  social_category TEXT,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_student_restricted_details PRIMARY KEY (student_id),
  CONSTRAINT uq_student_restricted_details_organization_id_student_id UNIQUE
    (organization_id, student_id),
  CONSTRAINT fk_student_restricted_details_organization_id_student_id FOREIGN
    KEY(organization_id, student_id) REFERENCES students (organization_id, id)
);
CREATE TABLE guardians (
  full_name TEXT NOT NULL,
  search_name TEXT NOT NULL,
  phone TEXT,
  other_phone TEXT,
  email TEXT,
  address TEXT,
  occupation TEXT,
  language TEXT,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_guardians PRIMARY KEY (id),
  CONSTRAINT uq_guardians_organization_id_id UNIQUE (organization_id, id)
);
CREATE INDEX ix_guardians_name ON guardians (organization_id, search_name);
CREATE INDEX ix_guardians_phone ON guardians (organization_id, phone);
CREATE TABLE guardian_links (
  student_id UUID NOT NULL,
  guardian_id UUID NOT NULL,
  relationship TEXT NOT NULL,
  is_main BOOLEAN NOT NULL,
  is_emergency BOOLEAN NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_guardian_links PRIMARY KEY (id),
  CONSTRAINT uq_guardian_links UNIQUE (organization_id, student_id, guardian_id),
  CONSTRAINT fk_guardian_links_organization_id_student_id FOREIGN KEY(organization_id,
    student_id) REFERENCES students (organization_id, id),
  CONSTRAINT fk_guardian_links_organization_id_guardian_id FOREIGN KEY(organization_id,
    guardian_id) REFERENCES guardians (organization_id, id),
  CONSTRAINT ck_guardian_links_relationship CHECK (relationship IN
    ('mother','father','grandparent','sibling','relative','legal_guardian','other'))
);
CREATE INDEX ix_guardian_links_guardian ON guardian_links (organization_id, guardian_id);
CREATE UNIQUE INDEX uq_guardian_links_main ON guardian_links (organization_id, student_id)
  WHERE is_main;
CREATE TABLE student_settings (
  school_id UUID NOT NULL,
  number_prefix TEXT NOT NULL,
  number_digits INTEGER NOT NULL,
  next_number INTEGER NOT NULL,
  pen BOOLEAN NOT NULL,
  apaar_id BOOLEAN NOT NULL,
  social_category BOOLEAN NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_student_settings PRIMARY KEY (school_id),
  CONSTRAINT fk_student_settings_organization_id_school_id FOREIGN KEY(organization_id,
    school_id) REFERENCES schools (organization_id, id)
);
CREATE TABLE admission_numbers (
  school_id UUID NOT NULL,
  key TEXT NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_admission_numbers PRIMARY KEY (school_id, key),
  CONSTRAINT uq_admission_numbers_organization_id_school_id_key UNIQUE (organization_id,
    school_id, key),
  CONSTRAINT fk_admission_numbers_organization_id_school_id FOREIGN KEY(organization_id,
    school_id) REFERENCES schools (organization_id, id)
);
CREATE TABLE houses (
  school_id UUID NOT NULL,
  name TEXT NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  status TEXT DEFAULT 'active' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_houses PRIMARY KEY (id),
  CONSTRAINT uq_houses_organization_id_school_id_id UNIQUE (organization_id, school_id, id),
  CONSTRAINT uq_houses_name UNIQUE (organization_id, school_id, name),
  CONSTRAINT fk_houses_organization_id_school_id FOREIGN KEY(organization_id, school_id)
    REFERENCES schools (organization_id, id),
  CONSTRAINT ck_houses_status CHECK (status IN ('active','inactive'))
);
CREATE TABLE admissions (
  student_id UUID NOT NULL,
  school_id UUID NOT NULL,
  campus_id UUID NOT NULL,
  number TEXT NOT NULL,
  number_key TEXT NOT NULL,
  joined_on DATE NOT NULL,
  last_day DATE,
  leaving_reason TEXT,
  leaving_note TEXT,
  certificate_number TEXT,
  certificate_key TEXT,
  certificate_issued_on DATE,
  certificate_document_id UUID,
  house_id UUID,
  latest BOOLEAN NOT NULL,
  latest_in_school BOOLEAN NOT NULL,
  kept_name TEXT,
  kept_search_name TEXT,
  kept_born_on DATE,
  kept_gender TEXT,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_admissions PRIMARY KEY (id),
  CONSTRAINT uq_admissions_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_admissions_organization_id_student_id_id UNIQUE (organization_id, student_id, id),
  CONSTRAINT uq_admissions_number UNIQUE (organization_id, school_id, number_key),
  CONSTRAINT uq_admissions_certificate UNIQUE (organization_id, school_id, certificate_key),
  CONSTRAINT fk_admissions_organization_id_student_id FOREIGN KEY(organization_id,
    student_id) REFERENCES students (organization_id, id),
  CONSTRAINT fk_admissions_campus FOREIGN KEY(organization_id, school_id, campus_id)
    REFERENCES campuses (organization_id, school_id, id),
  CONSTRAINT fk_admissions_house FOREIGN KEY(organization_id, school_id, house_id)
    REFERENCES houses (organization_id, school_id, id),
  CONSTRAINT ck_admissions_dates CHECK (last_day >= joined_on),
  CONSTRAINT ck_admissions_leaving_reason CHECK (leaving_reason IN
    ('completed','other_school','moved_away','other'))
);
CREATE INDEX ix_admissions_campus ON admissions (organization_id, campus_id);
CREATE INDEX ix_admissions_student ON admissions (organization_id, student_id);
CREATE UNIQUE INDEX uq_admissions_latest ON admissions (organization_id, student_id) WHERE latest;
CREATE TABLE enrolments (
  student_id UUID NOT NULL,
  admission_id UUID NOT NULL,
  school_id UUID NOT NULL,
  year_id UUID NOT NULL,
  year_class_id UUID NOT NULL,
  section_id UUID NOT NULL,
  starts_on DATE NOT NULL,
  ends_on DATE NOT NULL,
  roll_number INTEGER,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_enrolments PRIMARY KEY (id),
  CONSTRAINT uq_enrolments_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT fk_enrolments_admission FOREIGN KEY(organization_id, student_id, admission_id)
    REFERENCES admissions (organization_id, student_id, id),
  CONSTRAINT fk_enrolments_year FOREIGN KEY(organization_id, school_id, year_id) REFERENCES
    academic_years (organization_id, school_id, id),
  CONSTRAINT fk_enrolments_section FOREIGN KEY(organization_id, year_class_id, section_id)
    REFERENCES sections (organization_id, year_class_id, id),
  CONSTRAINT ck_enrolments_dates CHECK (ends_on >= starts_on),
  CONSTRAINT ck_enrolments_roll_number CHECK (roll_number BETWEEN 1 AND 9999)
);
CREATE INDEX ix_enrolments_section ON enrolments (organization_id, section_id);
CREATE INDEX ix_enrolments_student ON enrolments (organization_id, student_id);
CREATE INDEX ix_enrolments_year ON enrolments (organization_id, year_id);
CREATE TABLE subject_choices (
  student_id UUID NOT NULL,
  year_class_id UUID NOT NULL,
  combination_id UUID,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_subject_choices PRIMARY KEY (id),
  CONSTRAINT uq_subject_choices_organization_id_year_class_id_id UNIQUE (organization_id,
    year_class_id, id),
  CONSTRAINT uq_subject_choices_student UNIQUE (organization_id, student_id, year_class_id),
  CONSTRAINT fk_subject_choices_organization_id_student_id FOREIGN KEY(organization_id,
    student_id) REFERENCES students (organization_id, id),
  CONSTRAINT fk_subject_choices_organization_id_year_class_id FOREIGN KEY(organization_id,
    year_class_id) REFERENCES year_classes (organization_id, id),
  CONSTRAINT fk_subject_choices_combination FOREIGN KEY(organization_id, year_class_id,
    combination_id) REFERENCES subject_combinations (organization_id, year_class_id, id)
);
CREATE TABLE chosen_subjects (
  choice_id UUID NOT NULL,
  class_subject_id UUID NOT NULL,
  year_class_id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_chosen_subjects PRIMARY KEY (choice_id, class_subject_id),
  CONSTRAINT fk_chosen_subjects_choice FOREIGN KEY(organization_id, year_class_id,
    choice_id) REFERENCES subject_choices (organization_id, year_class_id, id),
  CONSTRAINT fk_chosen_subjects_subject FOREIGN KEY(organization_id, year_class_id,
    class_subject_id) REFERENCES class_subjects (organization_id, year_class_id, id)
);
CREATE INDEX ix_chosen_subjects_subject ON chosen_subjects (organization_id, class_subject_id);
CREATE TABLE student_documents (
  student_id UUID NOT NULL,
  admission_id UUID NOT NULL,
  name TEXT NOT NULL,
  file_key TEXT NOT NULL,
  media_type TEXT NOT NULL,
  size INTEGER NOT NULL,
  added_by UUID NOT NULL,
  added_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_student_documents PRIMARY KEY (id),
  CONSTRAINT uq_student_documents_organization_id_admission_id_id UNIQUE (organization_id,
    admission_id, id),
  CONSTRAINT fk_student_documents_admission FOREIGN KEY(organization_id, student_id,
    admission_id) REFERENCES admissions (organization_id, student_id, id),
  CONSTRAINT fk_student_documents_organization_id_added_by FOREIGN KEY(organization_id,
    added_by) REFERENCES users (organization_id, id),
  CONSTRAINT ck_student_documents_media_type CHECK (media_type IN
    ('application/pdf','image/jpeg'))
);
CREATE TABLE consent_purposes (
  school_id UUID NOT NULL,
  name TEXT NOT NULL,
  description TEXT NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  status TEXT DEFAULT 'active' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_consent_purposes PRIMARY KEY (id),
  CONSTRAINT uq_consent_purposes_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_consent_purposes_name UNIQUE (organization_id, school_id, name),
  CONSTRAINT fk_consent_purposes_organization_id_school_id FOREIGN KEY(organization_id,
    school_id) REFERENCES schools (organization_id, id),
  CONSTRAINT ck_consent_purposes_status CHECK (status IN ('active','inactive'))
);
CREATE TABLE consents (
  student_id UUID NOT NULL,
  admission_id UUID NOT NULL,
  purpose_id UUID,
  guardian_id UUID NOT NULL,
  guardian_name TEXT NOT NULL,
  state TEXT NOT NULL,
  "on" DATE NOT NULL,
  method TEXT NOT NULL,
  recorded_by UUID NOT NULL,
  recorded_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_consents PRIMARY KEY (id),
  CONSTRAINT fk_consents_admission FOREIGN KEY(organization_id, student_id, admission_id)
    REFERENCES admissions (organization_id, student_id, id),
  CONSTRAINT fk_consents_organization_id_purpose_id FOREIGN KEY(organization_id, purpose_id)
    REFERENCES consent_purposes (organization_id, id),
  CONSTRAINT fk_consents_organization_id_recorded_by FOREIGN KEY(organization_id,
    recorded_by) REFERENCES users (organization_id, id),
  CONSTRAINT ck_consents_method CHECK (method IN ('paper','in_person','email','phone')),
  CONSTRAINT ck_consents_state CHECK ((purpose_id IS NULL AND state = 'received') OR
    (purpose_id IS NOT NULL AND state IN ('given','withdrawn')))
);
CREATE INDEX ix_consents_student ON consents (organization_id, student_id);
CREATE TABLE student_imports (
  school_id UUID NOT NULL,
  campus_id UUID NOT NULL,
  year_id UUID NOT NULL,
  file_name TEXT NOT NULL,
  file_key TEXT,
  status TEXT NOT NULL,
  counts JSONB DEFAULT '{}'::jsonb NOT NULL,
  result JSONB DEFAULT '{}'::jsonb NOT NULL,
  separate JSONB DEFAULT '{}'::jsonb NOT NULL,
  started_by UUID NOT NULL,
  confirmed_by UUID,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_student_imports PRIMARY KEY (id),
  CONSTRAINT fk_student_imports_campus FOREIGN KEY(organization_id, school_id, campus_id)
    REFERENCES campuses (organization_id, school_id, id),
  CONSTRAINT fk_student_imports_year FOREIGN KEY(organization_id, school_id, year_id)
    REFERENCES academic_years (organization_id, school_id, id),
  CONSTRAINT fk_student_imports_organization_id_started_by FOREIGN KEY(organization_id,
    started_by) REFERENCES users (organization_id, id),
  CONSTRAINT fk_student_imports_organization_id_confirmed_by FOREIGN KEY(organization_id,
    confirmed_by) REFERENCES users (organization_id, id),
  CONSTRAINT ck_student_imports_status CHECK (status IN
    ('checking','problems','ready','saving','saved','cancelled','expired','failed'))
);
ALTER TABLE admissions ADD CONSTRAINT fk_admissions_certificate
  FOREIGN KEY (organization_id, id, certificate_document_id)
  REFERENCES student_documents (organization_id, admission_id, id);
"""

# One stay and one place on any day, and no roll number for two students of a section
# (research R1 to R3). A student who comes back to a section may have the same number again.
RULES = """
ALTER TABLE admissions ADD CONSTRAINT ex_admissions_dates EXCLUDE USING gist
  (organization_id WITH =, student_id WITH =, daterange(joined_on, last_day, '[]') WITH &&);
ALTER TABLE enrolments ADD CONSTRAINT ex_enrolments_place EXCLUDE USING gist
  (organization_id WITH =, student_id WITH =, daterange(starts_on, ends_on, '[]') WITH &&);
ALTER TABLE enrolments ADD CONSTRAINT ex_enrolments_roll EXCLUDE USING gist
  (organization_id WITH =, section_id WITH =, roll_number WITH =, student_id WITH <>)
  WHERE (roll_number IS NOT NULL) DEFERRABLE INITIALLY IMMEDIATE;
"""

PROTECTED = (
    "students",
    "student_restricted_details",
    "guardians",
    "guardian_links",
    "student_settings",
    "houses",
    "admissions",
    "enrolments",
    "subject_choices",
    "chosen_subjects",
    "consent_purposes",
    "student_imports",
)


def upgrade() -> None:
    run(TABLES)
    run(RULES)
    for table in PROTECTED:
        protect(table, "SELECT, INSERT, UPDATE, DELETE")
    # Deleted only together with a student who never had a place. Never changed.
    protect("student_documents", "SELECT, INSERT, DELETE")
    protect("consents", "SELECT, INSERT, DELETE")
    protect("admission_numbers", "SELECT, INSERT")
