"""Library tables (data-model.md). Changes to loans can only be added."""

from helpers import protect, run

revision = "0036"
down_revision = "0035"
branch_labels = None
depends_on = None

TABLES = """
CREATE TABLE library_settings (
  school_id UUID NOT NULL,
  enabled BOOLEAN DEFAULT 'false' NOT NULL,
  fee_head_id UUID,
  students JSONB NOT NULL,
  staff JSONB NOT NULL,
  skip_holidays BOOLEAN DEFAULT 'true' NOT NULL,
  hold_days INTEGER DEFAULT '3' NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_library_settings PRIMARY KEY (school_id),
  CONSTRAINT fk_library_settings_organization_id_school_id FOREIGN KEY(organization_id, school_id)
    REFERENCES schools (organization_id, id),
  CONSTRAINT ck_library_settings_hold CHECK (hold_days BETWEEN 1 AND 30)
);
CREATE TABLE library_titles (
  school_id UUID NOT NULL,
  name TEXT NOT NULL,
  authors TEXT NOT NULL,
  subject TEXT NOT NULL,
  language TEXT NOT NULL,
  isbn TEXT,
  publisher TEXT,
  search_text TEXT NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_library_titles PRIMARY KEY (id),
  CONSTRAINT uq_library_titles_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT fk_library_titles_organization_id_school_id FOREIGN KEY(organization_id, school_id)
    REFERENCES schools (organization_id, id)
);
CREATE INDEX ix_library_titles ON library_titles (organization_id, school_id, search_text);
CREATE TABLE library_copies (
  school_id UUID NOT NULL,
  campus_id UUID NOT NULL,
  title_id UUID NOT NULL,
  number TEXT NOT NULL,
  state TEXT NOT NULL,
  price BIGINT,
  reason TEXT,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_library_copies PRIMARY KEY (id),
  CONSTRAINT uq_library_copies_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_copy_number UNIQUE (organization_id, school_id, number),
  CONSTRAINT fk_library_copies_organization_id_school_id FOREIGN KEY(organization_id, school_id)
    REFERENCES schools (organization_id, id),
  CONSTRAINT fk_library_copies_organization_id_title_id FOREIGN KEY(organization_id, title_id)
    REFERENCES library_titles (organization_id, id),
  CONSTRAINT ck_library_copies_state CHECK (state IN
    ('available','on_loan','held','lost','damaged','withdrawn'))
);
CREATE INDEX ix_library_copies ON library_copies (organization_id, title_id);
CREATE TABLE library_loans (
  school_id UUID NOT NULL,
  campus_id UUID NOT NULL,
  copy_id UUID NOT NULL,
  student_id UUID,
  staff_id UUID,
  lent_on DATE NOT NULL,
  due_on DATE NOT NULL,
  renewals INTEGER DEFAULT '0' NOT NULL,
  returned_on DATE,
  ended_as TEXT,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_library_loans PRIMARY KEY (id),
  CONSTRAINT uq_library_loans_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT fk_library_loans_organization_id_school_id FOREIGN KEY(organization_id, school_id)
    REFERENCES schools (organization_id, id),
  CONSTRAINT fk_library_loans_organization_id_copy_id FOREIGN KEY(organization_id, copy_id)
    REFERENCES library_copies (organization_id, id),
  CONSTRAINT fk_library_loans_organization_id_student_id FOREIGN KEY(organization_id, student_id)
    REFERENCES students (organization_id, id),
  CONSTRAINT fk_library_loans_organization_id_staff_id FOREIGN KEY(organization_id, staff_id)
    REFERENCES staff (organization_id, id),
  CONSTRAINT ck_library_loans_one_borrower CHECK (num_nonnulls(student_id, staff_id) = 1),
  CONSTRAINT ck_library_loans_ended_as CHECK (ended_as IN ('returned','lost','damaged'))
);
CREATE INDEX ix_library_loans ON library_loans (organization_id, school_id, returned_on, due_on);
CREATE UNIQUE INDEX uq_library_open_loan ON library_loans (organization_id, copy_id) WHERE
    returned_on IS NULL;
CREATE TABLE library_loan_changes (
  loan_id UUID NOT NULL,
  what TEXT NOT NULL,
  earlier TEXT,
  reason TEXT NOT NULL,
  by UUID NOT NULL,
  at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_library_loan_changes PRIMARY KEY (id),
  CONSTRAINT fk_library_loan_changes_organization_id_loan_id FOREIGN KEY(organization_id, loan_id)
    REFERENCES library_loans (organization_id, id),
  CONSTRAINT fk_library_loan_changes_organization_id_by FOREIGN KEY(organization_id, by)
    REFERENCES users (organization_id, id)
);
CREATE INDEX ix_library_loan_changes ON library_loan_changes (organization_id, loan_id);
CREATE TABLE library_reservations (
  school_id UUID NOT NULL,
  campus_id UUID NOT NULL,
  title_id UUID NOT NULL,
  student_id UUID,
  staff_id UUID,
  asked_on DATE NOT NULL,
  state TEXT NOT NULL,
  copy_id UUID,
  held_until DATE,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_library_reservations PRIMARY KEY (id),
  CONSTRAINT fk_library_reservations_organization_id_school_id FOREIGN KEY(organization_id,
    school_id) REFERENCES schools (organization_id, id),
  CONSTRAINT fk_library_reservations_organization_id_title_id FOREIGN KEY(organization_id,
    title_id) REFERENCES library_titles (organization_id, id),
  CONSTRAINT fk_library_reservations_organization_id_copy_id FOREIGN KEY(organization_id, copy_id)
    REFERENCES library_copies (organization_id, id),
  CONSTRAINT fk_library_reservations_organization_id_student_id FOREIGN KEY(organization_id,
    student_id) REFERENCES students (organization_id, id),
  CONSTRAINT fk_library_reservations_organization_id_staff_id FOREIGN KEY(organization_id,
    staff_id) REFERENCES staff (organization_id, id),
  CONSTRAINT ck_library_reservations_one_borrower CHECK (num_nonnulls(student_id, staff_id) = 1),
  CONSTRAINT ck_library_reservations_state CHECK (state IN
    ('waiting','ready','done','cancelled','lapsed'))
);
CREATE INDEX ix_library_reservations ON library_reservations (organization_id, title_id, state);
CREATE UNIQUE INDEX uq_library_live_request ON library_reservations (organization_id, title_id,
    campus_id, coalesce(student_id, staff_id)) WHERE state IN ('waiting','ready');
CREATE TABLE library_charges (
  school_id UUID NOT NULL,
  campus_id UUID NOT NULL,
  loan_id UUID NOT NULL,
  kind TEXT NOT NULL,
  amount BIGINT NOT NULL,
  "on" DATE NOT NULL,
  state TEXT NOT NULL,
  fee_entry_id UUID,
  asked_by UUID,
  decided_by UUID,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_library_charges PRIMARY KEY (id),
  CONSTRAINT fk_library_charges_organization_id_school_id FOREIGN KEY(organization_id, school_id)
    REFERENCES schools (organization_id, id),
  CONSTRAINT fk_library_charges_organization_id_loan_id FOREIGN KEY(organization_id, loan_id)
    REFERENCES library_loans (organization_id, id),
  CONSTRAINT fk_library_charges_organization_id_asked_by FOREIGN KEY(organization_id, asked_by)
    REFERENCES users (organization_id, id),
  CONSTRAINT fk_library_charges_organization_id_decided_by FOREIGN KEY(organization_id,
    decided_by) REFERENCES users (organization_id, id),
  CONSTRAINT ck_library_charges_amount CHECK (amount > 0),
  CONSTRAINT ck_library_charges_kind CHECK (kind IN ('late','lost','damaged')),
  CONSTRAINT ck_library_charges_state CHECK (state IN
    ('open','charged','paid','waiting','waived')),
  CONSTRAINT ck_library_charges_second_person CHECK (decided_by IS NULL OR decided_by <> asked_by)
);
CREATE INDEX ix_library_charges ON library_charges (organization_id, loan_id);
CREATE TABLE library_stock_checks (
  school_id UUID NOT NULL,
  campus_id UUID NOT NULL,
  started_on DATE NOT NULL,
  closed_by UUID,
  approved BOOLEAN DEFAULT 'false' NOT NULL,
  missing JSONB DEFAULT '[]' NOT NULL,
  expected INTEGER DEFAULT '0' NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_library_stock_checks PRIMARY KEY (id),
  CONSTRAINT uq_library_stock_checks_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT fk_library_stock_checks_organization_id_school_id FOREIGN KEY(organization_id,
    school_id) REFERENCES schools (organization_id, id),
  CONSTRAINT fk_library_stock_checks_organization_id_closed_by FOREIGN KEY(organization_id,
    closed_by) REFERENCES users (organization_id, id)
);
CREATE UNIQUE INDEX uq_library_open_check ON library_stock_checks (organization_id, campus_id)
    WHERE closed_by IS NULL;
CREATE TABLE library_stock_seen (
  check_id UUID NOT NULL,
  copy_id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_library_stock_seen PRIMARY KEY (check_id, copy_id),
  CONSTRAINT fk_library_stock_seen_organization_id_check_id FOREIGN KEY(organization_id, check_id)
    REFERENCES library_stock_checks (organization_id, id),
  CONSTRAINT fk_library_stock_seen_organization_id_copy_id FOREIGN KEY(organization_id, copy_id)
    REFERENCES library_copies (organization_id, id)
);
CREATE TABLE library_digital (
  school_id UUID NOT NULL,
  name TEXT NOT NULL,
  subject TEXT NOT NULL,
  link TEXT,
  file_key TEXT,
  media_type TEXT,
  staff BOOLEAN NOT NULL,
  families BOOLEAN NOT NULL,
  confirmed_by UUID NOT NULL,
  removed_at TIMESTAMP WITH TIME ZONE,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_library_digital PRIMARY KEY (id),
  CONSTRAINT fk_library_digital_organization_id_school_id FOREIGN KEY(organization_id, school_id)
    REFERENCES schools (organization_id, id),
  CONSTRAINT fk_library_digital_organization_id_confirmed_by FOREIGN KEY(organization_id,
    confirmed_by) REFERENCES users (organization_id, id),
  CONSTRAINT ck_library_digital_file_or_link CHECK (num_nonnulls(file_key, link) = 1),
  CONSTRAINT ck_library_digital_audience CHECK (staff OR families)
);
"""


def upgrade() -> None:
    run(TABLES)
    for table in ("library_settings", "library_titles", "library_copies", "library_loans",
                  "library_reservations", "library_charges", "library_stock_checks",
                  "library_digital"):  # fmt: skip
        protect(table, "SELECT, INSERT, UPDATE")
    protect("library_loan_changes", "SELECT, INSERT")
    protect("library_stock_seen", "SELECT, INSERT")
