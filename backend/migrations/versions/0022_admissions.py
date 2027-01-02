"""Admissions tables (data-model.md). Applicants are apart from students until admitted."""

from helpers import protect, run

revision = "0022"
down_revision = "0021"
branch_labels = None
depends_on = None

TABLES = """
CREATE TABLE admission_settings (
  school_id UUID NOT NULL,
  enabled BOOLEAN DEFAULT 'false' NOT NULL,
  enquiry_form BOOLEAN DEFAULT 'false' NOT NULL,
  offer_days INTEGER DEFAULT '7' NOT NULL,
  keep_months INTEGER DEFAULT '12' NOT NULL,
  number_prefix TEXT DEFAULT 'ADM' NOT NULL,
  next_number INTEGER DEFAULT '1' NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_admission_settings PRIMARY KEY (school_id),
  CONSTRAINT fk_admission_settings_organization_id_school_id FOREIGN KEY(organization_id,
    school_id) REFERENCES schools (organization_id, id),
  CONSTRAINT ck_admission_settings_keep_months CHECK (keep_months BETWEEN 1 AND 24),
  CONSTRAINT ck_admission_settings_offer_days CHECK (offer_days BETWEEN 1 AND 90)
);
CREATE TABLE admission_notices (
  school_id UUID NOT NULL,
  number INTEGER NOT NULL,
  text TEXT NOT NULL,
  written_by UUID NOT NULL,
  at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_admission_notices PRIMARY KEY (id),
  CONSTRAINT uq_admission_notices_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_admission_notices_number UNIQUE (organization_id, school_id, number),
  CONSTRAINT fk_admission_notices_organization_id_school_id FOREIGN KEY(organization_id,
    school_id) REFERENCES schools (organization_id, id),
  CONSTRAINT fk_admission_notices_organization_id_written_by FOREIGN KEY(organization_id,
    written_by) REFERENCES users (organization_id, id),
  CONSTRAINT ck_admission_notices_number CHECK (number >= 1)
);
CREATE TABLE admission_rounds (
  school_id UUID NOT NULL,
  campus_id UUID NOT NULL,
  year_id UUID NOT NULL,
  name TEXT NOT NULL,
  opens_on DATE NOT NULL,
  closes_on DATE NOT NULL,
  status TEXT DEFAULT 'draft' NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_admission_rounds PRIMARY KEY (id),
  CONSTRAINT uq_admission_rounds_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_admission_rounds_organization_id_school_id_id UNIQUE (organization_id, school_id,
    id),
  CONSTRAINT uq_admission_rounds_name UNIQUE (organization_id, school_id, year_id, name),
  CONSTRAINT fk_rounds_campus FOREIGN KEY(organization_id, school_id, campus_id) REFERENCES
    campuses (organization_id, school_id, id),
  CONSTRAINT fk_rounds_year FOREIGN KEY(organization_id, school_id, year_id) REFERENCES
    academic_years (organization_id, school_id, id),
  CONSTRAINT ck_admission_rounds_status CHECK (status IN ('draft','open','closed')),
  CONSTRAINT ck_admission_rounds_dates CHECK (closes_on >= opens_on)
);
CREATE TABLE round_classes (
  school_id UUID NOT NULL,
  round_id UUID NOT NULL,
  class_id UUID NOT NULL,
  seats INTEGER NOT NULL,
  reference_date DATE,
  min_age_months INTEGER,
  max_age_months INTEGER,
  previous_class TEXT,
  documents JSONB DEFAULT '[]'::jsonb NOT NULL,
  application_fee BIGINT,
  application_fee_name TEXT,
  application_fee_required BOOLEAN DEFAULT 'false' NOT NULL,
  admission_fee BIGINT,
  admission_fee_name TEXT,
  young BOOLEAN NOT NULL,
  young_confirmed_by UUID NOT NULL,
  steps_on BOOLEAN DEFAULT 'false' NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_round_classes PRIMARY KEY (id),
  CONSTRAINT uq_round_classes_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_round_classes_organization_id_school_id_id UNIQUE (organization_id, school_id, id),
  CONSTRAINT uq_round_classes_young UNIQUE (organization_id, id, young),
  CONSTRAINT uq_round_classes_class UNIQUE (organization_id, round_id, class_id),
  CONSTRAINT fk_rc_round FOREIGN KEY(organization_id, school_id, round_id) REFERENCES
    admission_rounds (organization_id, school_id, id),
  CONSTRAINT fk_rc_class FOREIGN KEY(organization_id, school_id, class_id) REFERENCES classes
    (organization_id, school_id, id),
  CONSTRAINT fk_round_classes_organization_id_young_confirmed_by FOREIGN KEY(organization_id,
    young_confirmed_by) REFERENCES users (organization_id, id),
  CONSTRAINT ck_round_classes_seats CHECK (seats >= 0),
  CONSTRAINT ck_round_classes_no_screening CHECK (NOT (young AND steps_on)),
  CONSTRAINT ck_round_classes_ages CHECK (min_age_months IS NULL OR max_age_months IS NULL OR
    min_age_months <= max_age_months),
  CONSTRAINT ck_round_classes_reference CHECK ((min_age_months IS NULL AND max_age_months IS NULL)
    OR reference_date IS NOT NULL),
  CONSTRAINT ck_round_classes_fees CHECK (application_fee > 0 AND admission_fee > 0)
);
CREATE TABLE applications (
  school_id UUID NOT NULL,
  campus_id UUID NOT NULL,
  round_class_id UUID NOT NULL,
  number TEXT NOT NULL,
  full_name TEXT,
  search_name TEXT,
  born_on DATE,
  gender TEXT,
  address TEXT,
  mother_tongue TEXT,
  nationality TEXT,
  previous_school TEXT,
  previous_class TEXT,
  social_category TEXT,
  notice_id UUID NOT NULL,
  consented_at TIMESTAMP WITH TIME ZONE NOT NULL,
  source TEXT NOT NULL,
  entered_by UUID,
  late_reason TEXT,
  code_hash BYTEA,
  failed_tries INTEGER DEFAULT '0' NOT NULL,
  blocked_until TIMESTAMP WITH TIME ZONE,
  status TEXT DEFAULT 'received' NOT NULL,
  waiting_position INTEGER,
  offer_last_day DATE,
  checked_at TIMESTAMP WITH TIME ZONE,
  student_id UUID,
  admission_id UUID,
  closed_at TIMESTAMP WITH TIME ZONE,
  scrubbed_at TIMESTAMP WITH TIME ZONE,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_applications PRIMARY KEY (id),
  CONSTRAINT uq_applications_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_applications_organization_id_school_id_id UNIQUE (organization_id, school_id, id),
  CONSTRAINT uq_applications_number UNIQUE (organization_id, school_id, number),
  CONSTRAINT uq_applications_student UNIQUE (organization_id, student_id),
  CONSTRAINT fk_applications_class FOREIGN KEY(organization_id, school_id, round_class_id)
    REFERENCES round_classes (organization_id, school_id, id),
  CONSTRAINT fk_applications_campus FOREIGN KEY(organization_id, school_id, campus_id) REFERENCES
    campuses (organization_id, school_id, id),
  CONSTRAINT fk_applications_organization_id_notice_id FOREIGN KEY(organization_id, notice_id)
    REFERENCES admission_notices (organization_id, id),
  CONSTRAINT fk_applications_organization_id_entered_by FOREIGN KEY(organization_id, entered_by)
    REFERENCES users (organization_id, id),
  CONSTRAINT fk_applications_organization_id_student_id FOREIGN KEY(organization_id, student_id)
    REFERENCES students (organization_id, id),
  CONSTRAINT fk_applications_organization_id_admission_id FOREIGN KEY(organization_id,
    admission_id) REFERENCES admissions (organization_id, id),
  CONSTRAINT ck_applications_status CHECK (status IN ('received','waiting_list','offered',
    'accepted','admitted','not_selected','withdrawn')),
  CONSTRAINT ck_applications_gender CHECK (gender IN ('female','male','other','not_stated')),
  CONSTRAINT ck_applications_source CHECK (source IN ('family','office','state')),
  CONSTRAINT ck_applications_entered_by CHECK ((source = 'family') = (entered_by IS NULL)),
  CONSTRAINT ck_applications_admitted CHECK ((status = 'admitted') = (student_id IS NOT NULL)),
  CONSTRAINT ck_applications_wait CHECK ((status = 'waiting_list') = (waiting_position IS NOT
    NULL)),
  CONSTRAINT ck_applications_details CHECK (scrubbed_at IS NOT NULL OR (full_name IS NOT NULL AND
    born_on IS NOT NULL AND gender IS NOT NULL))
);
CREATE INDEX ix_applications_class ON applications (organization_id, round_class_id, status);
CREATE INDEX ix_applications_same ON applications (organization_id, born_on, search_name);
CREATE TABLE applicant_guardians (
  application_id UUID NOT NULL,
  position INTEGER NOT NULL,
  full_name TEXT NOT NULL,
  relationship TEXT NOT NULL,
  phone TEXT NOT NULL,
  email TEXT,
  address TEXT,
  occupation TEXT,
  is_main BOOLEAN NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_applicant_guardians PRIMARY KEY (id),
  CONSTRAINT uq_ag_position UNIQUE (organization_id, application_id, position),
  CONSTRAINT fk_ag_application FOREIGN KEY(organization_id, application_id) REFERENCES
    applications (organization_id, id),
  CONSTRAINT ck_applicant_guardians_relationship CHECK (relationship IN ('mother','father',
    'grandparent','sibling','relative','legal_guardian','other')),
  CONSTRAINT ck_applicant_guardians_position CHECK (position BETWEEN 0 AND 3)
);
CREATE TABLE applicant_documents (
  application_id UUID NOT NULL,
  kind TEXT NOT NULL,
  file_key TEXT NOT NULL,
  media_type TEXT NOT NULL,
  size INTEGER NOT NULL,
  added_by UUID,
  added_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  checked_by UUID,
  checked_at TIMESTAMP WITH TIME ZONE,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_applicant_documents PRIMARY KEY (id),
  CONSTRAINT fk_ad_application FOREIGN KEY(organization_id, application_id) REFERENCES
    applications (organization_id, id),
  CONSTRAINT fk_applicant_documents_organization_id_added_by FOREIGN KEY(organization_id,
    added_by) REFERENCES users (organization_id, id),
  CONSTRAINT fk_applicant_documents_organization_id_checked_by FOREIGN KEY(organization_id,
    checked_by) REFERENCES users (organization_id, id),
  CONSTRAINT ck_applicant_documents_kind CHECK (kind IN ('birth_certificate','previous_report',
    'transfer_certificate','photograph','address_proof','category_certificate','other'))
);
CREATE INDEX ix_applicant_documents ON applicant_documents (organization_id, application_id);
CREATE TABLE document_requests (
  application_id UUID NOT NULL,
  kind TEXT NOT NULL,
  note TEXT,
  asked_by UUID NOT NULL,
  asked_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  done_at TIMESTAMP WITH TIME ZONE,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_document_requests PRIMARY KEY (id),
  CONSTRAINT fk_dr_application FOREIGN KEY(organization_id, application_id) REFERENCES
    applications (organization_id, id),
  CONSTRAINT fk_document_requests_organization_id_asked_by FOREIGN KEY(organization_id, asked_by)
    REFERENCES users (organization_id, id),
  CONSTRAINT ck_document_requests_kind CHECK (kind IN ('birth_certificate','previous_report',
    'transfer_certificate','photograph','address_proof','category_certificate','other'))
);
CREATE TABLE check_overrides (
  application_id UUID NOT NULL,
  check_name TEXT NOT NULL,
  reason TEXT NOT NULL,
  by UUID NOT NULL,
  at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_check_overrides PRIMARY KEY (id),
  CONSTRAINT fk_co_application FOREIGN KEY(organization_id, application_id) REFERENCES
    applications (organization_id, id),
  CONSTRAINT fk_check_overrides_organization_id_by FOREIGN KEY(organization_id, by) REFERENCES
    users (organization_id, id),
  CONSTRAINT ck_check_overrides_check_name CHECK (check_name IN ('age','previous_class',
    'documents'))
);
CREATE TABLE decisions (
  application_id UUID NOT NULL,
  kind TEXT NOT NULL,
  last_day DATE,
  position INTEGER,
  reason TEXT,
  over_seats_reason TEXT,
  by UUID,
  at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_decisions PRIMARY KEY (id),
  CONSTRAINT fk_decisions_application FOREIGN KEY(organization_id, application_id) REFERENCES
    applications (organization_id, id),
  CONSTRAINT fk_decisions_organization_id_by FOREIGN KEY(organization_id, by) REFERENCES users
    (organization_id, id),
  CONSTRAINT ck_decisions_kind CHECK (kind IN ('offer','waiting','not_selected','accepted',
    'declined','withdrawn'))
);
CREATE INDEX ix_decisions_application ON decisions (organization_id, application_id);
CREATE TABLE draws (
  round_class_id UUID NOT NULL,
  participants JSONB NOT NULL,
  reason TEXT,
  by UUID NOT NULL,
  at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_draws PRIMARY KEY (id),
  CONSTRAINT fk_draws_organization_id_round_class_id FOREIGN KEY(organization_id, round_class_id)
    REFERENCES round_classes (organization_id, id),
  CONSTRAINT fk_draws_organization_id_by FOREIGN KEY(organization_id, by) REFERENCES users
    (organization_id, id)
);
CREATE TABLE selection_steps (
  round_class_id UUID NOT NULL,
  young BOOLEAN DEFAULT 'false' NOT NULL,
  kind TEXT NOT NULL,
  "on" DATE NOT NULL,
  starts_at TEXT NOT NULL,
  place TEXT NOT NULL,
  bring TEXT,
  places INTEGER NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_selection_steps PRIMARY KEY (id),
  CONSTRAINT uq_selection_steps_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT fk_steps_class FOREIGN KEY(organization_id, round_class_id, young) REFERENCES
    round_classes (organization_id, id, young),
  CONSTRAINT ck_selection_steps_no_screening CHECK (NOT young),
  CONSTRAINT ck_selection_steps_kind CHECK (kind IN ('test','interview')),
  CONSTRAINT ck_selection_steps_places CHECK (places > 0)
);
CREATE TABLE step_places (
  step_id UUID NOT NULL,
  application_id UUID NOT NULL,
  marks INTEGER,
  remark TEXT,
  absent BOOLEAN DEFAULT 'false' NOT NULL,
  recorded_by UUID,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_step_places PRIMARY KEY (step_id, application_id),
  CONSTRAINT fk_step_places_organization_id_step_id FOREIGN KEY(organization_id, step_id)
    REFERENCES selection_steps (organization_id, id),
  CONSTRAINT fk_sp_application FOREIGN KEY(organization_id, application_id) REFERENCES
    applications (organization_id, id),
  CONSTRAINT fk_step_places_organization_id_recorded_by FOREIGN KEY(organization_id, recorded_by)
    REFERENCES users (organization_id, id),
  CONSTRAINT ck_step_places_marks CHECK (marks IS NULL OR NOT absent)
);
CREATE TABLE enquiries (
  school_id UUID NOT NULL,
  contact_name TEXT,
  phone TEXT,
  child_name TEXT,
  class_id UUID,
  source TEXT NOT NULL,
  notes TEXT,
  responsible_id UUID,
  next_on DATE,
  status TEXT DEFAULT 'open' NOT NULL,
  reason TEXT,
  application_id UUID,
  closed_at TIMESTAMP WITH TIME ZONE,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_enquiries PRIMARY KEY (id),
  CONSTRAINT fk_enquiries_class FOREIGN KEY(organization_id, school_id, class_id) REFERENCES
    classes (organization_id, school_id, id),
  CONSTRAINT fk_enquiries_organization_id_school_id FOREIGN KEY(organization_id, school_id)
    REFERENCES schools (organization_id, id),
  CONSTRAINT fk_enquiries_organization_id_responsible_id FOREIGN KEY(organization_id,
    responsible_id) REFERENCES users (organization_id, id),
  CONSTRAINT fk_enquiries_application FOREIGN KEY(organization_id, application_id) REFERENCES
    applications (organization_id, id),
  CONSTRAINT ck_enquiries_status CHECK (status IN ('open','applied','closed')),
  CONSTRAINT ck_enquiries_source CHECK (source IN ('phone','visit','website','referral',
    'advertisement','other')),
  CONSTRAINT ck_enquiries_applied CHECK ((status = 'applied') = (application_id IS NOT NULL)),
  CONSTRAINT ck_enquiries_closed CHECK (status <> 'closed' OR reason IS NOT NULL)
);
CREATE INDEX ix_enquiries_school ON enquiries (organization_id, school_id, status);
CREATE TABLE applicant_sessions (
  application_id UUID NOT NULL,
  token_hash BYTEA NOT NULL,
  last_used_at TIMESTAMP WITH TIME ZONE NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_applicant_sessions PRIMARY KEY (id),
  CONSTRAINT fk_as_application FOREIGN KEY(organization_id, application_id) REFERENCES
    applications (organization_id, id),
  CONSTRAINT uq_applicant_sessions_token UNIQUE (organization_id, token_hash)
);
CREATE TABLE public_requests (
  kind TEXT NOT NULL,
  ip TEXT NOT NULL,
  school_id UUID,
  at TIMESTAMP WITH TIME ZONE NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_public_requests PRIMARY KEY (id)
);
CREATE INDEX ix_public_requests ON public_requests (organization_id, kind, ip, at);
"""

CHANGE = "SELECT, INSERT, UPDATE"
REMOVE = "SELECT, INSERT, UPDATE, DELETE"
ADD_ONLY = "SELECT, INSERT"
GRANTS = {
    "admission_settings": CHANGE,
    "admission_notices": ADD_ONLY,
    "admission_rounds": REMOVE,
    "round_classes": REMOVE,
    "applications": CHANGE,
    "applicant_guardians": REMOVE,
    "applicant_documents": REMOVE,
    "document_requests": CHANGE,
    "check_overrides": ADD_ONLY,
    "decisions": ADD_ONLY,
    "draws": ADD_ONLY,
    "selection_steps": REMOVE,
    "step_places": REMOVE,
    "enquiries": CHANGE,
    "applicant_sessions": REMOVE,
    "public_requests": REMOVE,
}


def upgrade() -> None:
    run(TABLES)
    for table, grant in GRANTS.items():
        protect(table, grant)


def downgrade() -> None:
    for table in reversed(GRANTS):
        run(f"DROP TABLE {table}")
