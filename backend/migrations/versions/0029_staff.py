"""Staff and payroll tables (data-model.md). An approved month of salaries cannot change."""

from alembic import op
from helpers import protect, run

revision = "0029"
down_revision = "0028"
branch_labels = None
depends_on = None

TABLES = """
CREATE TABLE hr_settings (
  school_id UUID NOT NULL,
  enabled BOOLEAN DEFAULT 'false' NOT NULL,
  leave_year_month INTEGER DEFAULT '4' NOT NULL,
  number_prefix TEXT DEFAULT 'EMP' NOT NULL,
  next_number INTEGER DEFAULT '1' NOT NULL,
  teaching_offs JSONB DEFAULT '[7]'::jsonb NOT NULL,
  other_offs JSONB DEFAULT '[7]'::jsonb NOT NULL,
  day_basis TEXT DEFAULT 'month' NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_hr_settings PRIMARY KEY (school_id),
  CONSTRAINT fk_hr_settings_organization_id_school_id FOREIGN KEY(organization_id, school_id)
    REFERENCES schools (organization_id, id),
  CONSTRAINT ck_hr_settings_leave_year_month CHECK (leave_year_month BETWEEN 1 AND 12),
  CONSTRAINT ck_hr_settings_day_basis CHECK (day_basis IN ('month','thirty','twenty_six'))
);
CREATE TABLE staff (
  school_id UUID NOT NULL,
  campus_id UUID NOT NULL,
  user_id UUID,
  employee_number TEXT NOT NULL,
  full_name TEXT NOT NULL,
  search_name TEXT NOT NULL,
  born_on DATE NOT NULL,
  gender TEXT NOT NULL,
  phone TEXT NOT NULL,
  email TEXT,
  address TEXT,
  emergency_name TEXT,
  emergency_phone TEXT,
  teaching BOOLEAN NOT NULL,
  designation TEXT NOT NULL,
  department TEXT,
  employment_type TEXT NOT NULL,
  joined_on DATE NOT NULL,
  qualifications TEXT,
  earlier_work TEXT,
  weekly_offs JSONB,
  left_on DATE,
  leaving_reason TEXT,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_staff PRIMARY KEY (id),
  CONSTRAINT uq_staff_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_staff_organization_id_school_id_id UNIQUE (organization_id, school_id, id),
  CONSTRAINT uq_staff_number UNIQUE (organization_id, school_id, employee_number),
  CONSTRAINT uq_staff_account UNIQUE (organization_id, user_id),
  CONSTRAINT fk_staff_campus FOREIGN KEY(organization_id, school_id, campus_id) REFERENCES
    campuses (organization_id, school_id, id),
  CONSTRAINT fk_staff_organization_id_user_id FOREIGN KEY(organization_id, user_id) REFERENCES
    users (organization_id, id),
  CONSTRAINT ck_staff_gender CHECK (gender IN ('female','male','other','not_stated')),
  CONSTRAINT ck_staff_employment_type CHECK (employment_type IN ('permanent','probation',
    'contract','part_time')),
  CONSTRAINT ck_staff_left CHECK (left_on IS NULL OR left_on >= joined_on)
);
CREATE INDEX ix_staff_school ON staff (organization_id, school_id, search_name);
CREATE TABLE staff_private (
  staff_id UUID NOT NULL,
  pan BYTEA,
  bank_account BYTEA,
  bank_code BYTEA,
  fund_number BYTEA,
  insurance_number BYTEA,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_staff_private PRIMARY KEY (staff_id),
  CONSTRAINT fk_staff_private_staff FOREIGN KEY(organization_id, staff_id) REFERENCES staff
    (organization_id, id)
);
CREATE TABLE staff_corrections (
  staff_id UUID NOT NULL,
  text TEXT NOT NULL,
  asked_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  decided_by UUID,
  accepted BOOLEAN,
  note TEXT,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_staff_corrections PRIMARY KEY (id),
  CONSTRAINT fk_staff_corrections_staff FOREIGN KEY(organization_id, staff_id) REFERENCES staff
    (organization_id, id),
  CONSTRAINT fk_staff_corrections_organization_id_decided_by FOREIGN KEY(organization_id,
    decided_by) REFERENCES users (organization_id, id)
);
CREATE INDEX ix_staff_corrections ON staff_corrections (organization_id, staff_id);
CREATE TABLE staff_documents (
  staff_id UUID NOT NULL,
  kind TEXT NOT NULL,
  file_key TEXT NOT NULL,
  media_type TEXT NOT NULL,
  size INTEGER NOT NULL,
  expires_on DATE,
  added_by UUID NOT NULL,
  added_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_staff_documents PRIMARY KEY (id),
  CONSTRAINT fk_staff_documents_staff FOREIGN KEY(organization_id, staff_id) REFERENCES staff
    (organization_id, id),
  CONSTRAINT fk_staff_documents_organization_id_added_by FOREIGN KEY(organization_id, added_by)
    REFERENCES users (organization_id, id)
);
CREATE INDEX ix_staff_documents ON staff_documents (organization_id, staff_id);
CREATE TABLE leave_types (
  school_id UUID NOT NULL,
  name TEXT NOT NULL,
  days_per_year INTEGER NOT NULL,
  carry_over INTEGER NOT NULL,
  half_days BOOLEAN NOT NULL,
  paid BOOLEAN NOT NULL,
  active BOOLEAN NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_leave_types PRIMARY KEY (id),
  CONSTRAINT uq_leave_types_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_leave_types_name UNIQUE (organization_id, school_id, name),
  CONSTRAINT fk_leave_types_organization_id_school_id FOREIGN KEY(organization_id, school_id)
    REFERENCES schools (organization_id, id),
  CONSTRAINT ck_leave_types_days CHECK (days_per_year >= 0 AND carry_over >= 0)
);
CREATE TABLE leave_requests_staff (
  school_id UUID NOT NULL,
  staff_id UUID NOT NULL,
  type_id UUID NOT NULL,
  first_day DATE NOT NULL,
  last_day DATE NOT NULL,
  half BOOLEAN NOT NULL,
  days INTEGER NOT NULL,
  unpaid_days INTEGER DEFAULT '0' NOT NULL,
  reason TEXT,
  status TEXT DEFAULT 'waiting' NOT NULL,
  asked_by UUID NOT NULL,
  decided_by UUID,
  decided_at TIMESTAMP WITH TIME ZONE,
  note TEXT,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_leave_requests_staff PRIMARY KEY (id),
  CONSTRAINT uq_leave_requests_staff_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT fk_staff_leave_staff FOREIGN KEY(organization_id, staff_id) REFERENCES staff
    (organization_id, id),
  CONSTRAINT fk_staff_leave_type FOREIGN KEY(organization_id, type_id) REFERENCES leave_types
    (organization_id, id),
  CONSTRAINT fk_leave_requests_staff_organization_id_asked_by FOREIGN KEY(organization_id,
    asked_by) REFERENCES users (organization_id, id),
  CONSTRAINT fk_leave_requests_staff_organization_id_decided_by FOREIGN KEY(organization_id,
    decided_by) REFERENCES users (organization_id, id),
  CONSTRAINT ck_leave_requests_staff_status CHECK (status IN ('waiting','approved','refused',
    'withdrawn','cancelled')),
  CONSTRAINT ck_leave_requests_staff_dates CHECK (last_day >= first_day),
  CONSTRAINT ck_leave_requests_staff_second_person CHECK (decided_by <> asked_by)
);
CREATE INDEX ix_staff_leave ON leave_requests_staff (organization_id, staff_id, first_day);
CREATE TABLE leave_entries (
  staff_id UUID NOT NULL,
  type_id UUID NOT NULL,
  leave_year INTEGER NOT NULL,
  days INTEGER NOT NULL,
  kind TEXT NOT NULL,
  request_id UUID,
  reason TEXT,
  by UUID,
  at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_leave_entries PRIMARY KEY (id),
  CONSTRAINT fk_leave_entries_staff FOREIGN KEY(organization_id, staff_id) REFERENCES staff
    (organization_id, id),
  CONSTRAINT fk_leave_entries_type FOREIGN KEY(organization_id, type_id) REFERENCES leave_types
    (organization_id, id),
  CONSTRAINT fk_leave_entries_request FOREIGN KEY(organization_id, request_id) REFERENCES
    leave_requests_staff (organization_id, id),
  CONSTRAINT fk_leave_entries_organization_id_by FOREIGN KEY(organization_id, by) REFERENCES users
    (organization_id, id),
  CONSTRAINT ck_leave_entries_kind CHECK (kind IN ('grant','carried','taken','returned','adjusted'))
);
CREATE INDEX ix_leave_entries ON leave_entries (organization_id, staff_id, leave_year);
CREATE UNIQUE INDEX uq_leave_entries_grant ON leave_entries (organization_id, staff_id, type_id,
    leave_year, kind) WHERE kind IN ('grant','carried');
CREATE TABLE staff_days (
  staff_id UUID NOT NULL,
  \"on\" DATE NOT NULL,
  status TEXT NOT NULL,
  recorded_by UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_staff_days PRIMARY KEY (staff_id, \"on\"),
  CONSTRAINT fk_staff_days_staff FOREIGN KEY(organization_id, staff_id) REFERENCES staff
    (organization_id, id),
  CONSTRAINT fk_staff_days_organization_id_recorded_by FOREIGN KEY(organization_id, recorded_by)
    REFERENCES users (organization_id, id),
  CONSTRAINT ck_staff_days_status CHECK (status IN ('present','absent','half','late'))
);
CREATE INDEX ix_staff_days_on ON staff_days (organization_id, \"on\");
CREATE TABLE staff_day_changes (
  school_id UUID NOT NULL,
  staff_id UUID NOT NULL,
  \"on\" DATE NOT NULL,
  \"old\" TEXT,
  \"new\" TEXT NOT NULL,
  reason TEXT NOT NULL,
  asked_by UUID NOT NULL,
  decided_by UUID,
  approved BOOLEAN,
  note TEXT,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_staff_day_changes PRIMARY KEY (id),
  CONSTRAINT fk_staff_day_changes_staff FOREIGN KEY(organization_id, staff_id) REFERENCES staff
    (organization_id, id),
  CONSTRAINT fk_staff_day_changes_organization_id_asked_by FOREIGN KEY(organization_id, asked_by)
    REFERENCES users (organization_id, id),
  CONSTRAINT fk_staff_day_changes_organization_id_decided_by FOREIGN KEY(organization_id,
    decided_by) REFERENCES users (organization_id, id),
  CONSTRAINT ck_staff_day_changes_new CHECK (new IN ('present','absent','half','late')),
  CONSTRAINT ck_staff_day_changes_second_person CHECK (decided_by <> asked_by)
);
CREATE INDEX ix_staff_day_changes ON staff_day_changes (organization_id, staff_id, \"on\");
CREATE TABLE attendance_months (
  school_id UUID NOT NULL,
  campus_id UUID NOT NULL,
  month DATE NOT NULL,
  closed_by UUID NOT NULL,
  at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_attendance_months PRIMARY KEY (id),
  CONSTRAINT uq_attendance_months UNIQUE (organization_id, school_id, campus_id, month),
  CONSTRAINT fk_am_campus FOREIGN KEY(organization_id, school_id, campus_id) REFERENCES campuses
    (organization_id, school_id, id),
  CONSTRAINT fk_attendance_months_organization_id_closed_by FOREIGN KEY(organization_id,
    closed_by) REFERENCES users (organization_id, id)
);
CREATE TABLE salary_parts (
  school_id UUID NOT NULL,
  name TEXT NOT NULL,
  kind TEXT NOT NULL,
  wage BOOLEAN NOT NULL,
  active BOOLEAN NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_salary_parts PRIMARY KEY (id),
  CONSTRAINT uq_salary_parts_name UNIQUE (organization_id, school_id, name),
  CONSTRAINT fk_salary_parts_organization_id_school_id FOREIGN KEY(organization_id, school_id)
    REFERENCES schools (organization_id, id),
  CONSTRAINT ck_salary_parts_kind CHECK (kind IN ('earning','deduction'))
);
CREATE TABLE salaries (
  staff_id UUID NOT NULL,
  from_day DATE NOT NULL,
  lines JSONB NOT NULL,
  by UUID NOT NULL,
  at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_salaries PRIMARY KEY (id),
  CONSTRAINT fk_salaries_staff FOREIGN KEY(organization_id, staff_id) REFERENCES staff
    (organization_id, id),
  CONSTRAINT fk_salaries_organization_id_by FOREIGN KEY(organization_id, by) REFERENCES users
    (organization_id, id)
);
CREATE INDEX ix_salaries ON salaries (organization_id, staff_id, from_day);
CREATE TABLE rate_sets (
  school_id UUID NOT NULL,
  kind TEXT NOT NULL,
  from_day DATE NOT NULL,
  data JSONB NOT NULL,
  confirmed_by UUID NOT NULL,
  at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_rate_sets PRIMARY KEY (id),
  CONSTRAINT fk_rate_sets_organization_id_school_id FOREIGN KEY(organization_id, school_id)
    REFERENCES schools (organization_id, id),
  CONSTRAINT fk_rate_sets_organization_id_confirmed_by FOREIGN KEY(organization_id, confirmed_by)
    REFERENCES users (organization_id, id),
  CONSTRAINT ck_rate_sets_kind CHECK (kind IN ('fund','insurance','professional_tax'))
);
CREATE INDEX ix_rate_sets ON rate_sets (organization_id, school_id, kind, from_day);
CREATE TABLE advances (
  staff_id UUID NOT NULL,
  amount BIGINT NOT NULL,
  monthly BIGINT NOT NULL,
  given_on DATE NOT NULL,
  reason TEXT NOT NULL,
  closed BOOLEAN DEFAULT 'false' NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_advances PRIMARY KEY (id),
  CONSTRAINT fk_advances_staff FOREIGN KEY(organization_id, staff_id) REFERENCES staff
    (organization_id, id),
  CONSTRAINT ck_advances_amounts CHECK (amount > 0 AND monthly > 0)
);
CREATE INDEX ix_advances ON advances (organization_id, staff_id);
CREATE TABLE payroll_months (
  school_id UUID NOT NULL,
  month DATE NOT NULL,
  status TEXT DEFAULT 'draft' NOT NULL,
  prepared_by UUID NOT NULL,
  approved_by UUID,
  approved_at TIMESTAMP WITH TIME ZONE,
  paid_on DATE,
  method TEXT,
  reference TEXT,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_payroll_months PRIMARY KEY (id),
  CONSTRAINT uq_payroll_months_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_payroll_months UNIQUE (organization_id, school_id, month),
  CONSTRAINT fk_payroll_months_organization_id_school_id FOREIGN KEY(organization_id, school_id)
    REFERENCES schools (organization_id, id),
  CONSTRAINT fk_payroll_months_organization_id_prepared_by FOREIGN KEY(organization_id,
    prepared_by) REFERENCES users (organization_id, id),
  CONSTRAINT fk_payroll_months_organization_id_approved_by FOREIGN KEY(organization_id,
    approved_by) REFERENCES users (organization_id, id),
  CONSTRAINT ck_payroll_months_status CHECK (status IN ('draft','approved','paid')),
  CONSTRAINT ck_payroll_months_second_person CHECK (approved_by <> prepared_by),
  CONSTRAINT ck_payroll_months_approved CHECK (status = 'draft' OR approved_by IS NOT NULL)
);
CREATE TABLE month_inputs (
  month_id UUID NOT NULL,
  staff_id UUID NOT NULL,
  income_tax BIGINT DEFAULT '0' NOT NULL,
  adjustment BIGINT DEFAULT '0' NOT NULL,
  adjustment_reason TEXT,
  advance_amount BIGINT,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_month_inputs PRIMARY KEY (month_id, staff_id),
  CONSTRAINT fk_month_inputs_month FOREIGN KEY(organization_id, month_id) REFERENCES
    payroll_months (organization_id, id),
  CONSTRAINT fk_month_inputs_staff FOREIGN KEY(organization_id, staff_id) REFERENCES staff
    (organization_id, id)
);
CREATE TABLE slips (
  month_id UUID NOT NULL,
  staff_id UUID NOT NULL,
  days_paid INTEGER NOT NULL,
  days_unpaid INTEGER NOT NULL,
  lines JSONB NOT NULL,
  gross BIGINT NOT NULL,
  deductions BIGINT NOT NULL,
  net BIGINT NOT NULL,
  employer BIGINT NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_slips PRIMARY KEY (id),
  CONSTRAINT uq_slips_person UNIQUE (organization_id, month_id, staff_id),
  CONSTRAINT fk_slips_month FOREIGN KEY(organization_id, month_id) REFERENCES payroll_months
    (organization_id, id),
  CONSTRAINT fk_slips_staff FOREIGN KEY(organization_id, staff_id) REFERENCES staff
    (organization_id, id),
  CONSTRAINT ck_slips_net CHECK (net = gross - deductions AND net >= 0)
);
CREATE INDEX ix_slips_staff ON slips (organization_id, staff_id);
CREATE TABLE letters (
  school_id UUID NOT NULL,
  staff_id UUID NOT NULL,
  kind TEXT NOT NULL,
  number TEXT NOT NULL,
  content JSONB NOT NULL,
  by UUID NOT NULL,
  at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_letters PRIMARY KEY (id),
  CONSTRAINT uq_letters_number UNIQUE (organization_id, school_id, number),
  CONSTRAINT fk_letters_staff FOREIGN KEY(organization_id, staff_id) REFERENCES staff
    (organization_id, id),
  CONSTRAINT fk_letters_organization_id_school_id FOREIGN KEY(organization_id, school_id)
    REFERENCES schools (organization_id, id),
  CONSTRAINT fk_letters_organization_id_by FOREIGN KEY(organization_id, by) REFERENCES users
    (organization_id, id),
  CONSTRAINT ck_letters_kind CHECK (kind IN ('experience','relieving'))
);
"""

# Slips and typed amounts change only while their month is a draft.
LOCK_LINES = """
CREATE FUNCTION refuse_locked_month() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE of_month uuid := CASE WHEN TG_OP = 'DELETE' THEN OLD.month_id ELSE NEW.month_id END;
BEGIN
  IF (SELECT status FROM payroll_months WHERE id = of_month) <> 'draft' THEN
    RAISE EXCEPTION 'an approved month cannot change';
  END IF;
  IF TG_OP = 'UPDATE' AND NEW.month_id <> OLD.month_id THEN
    RAISE EXCEPTION 'a line stays in its month';
  END IF;
  RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
END $$
"""

# After approval only the payment can be recorded, and it is recorded once.
LOCK_MONTH = """
CREATE FUNCTION refuse_month_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF OLD.status = 'paid' OR NOT (NEW.status = 'paid' AND NEW.school_id = OLD.school_id
      AND NEW.month = OLD.month AND NEW.prepared_by = OLD.prepared_by
      AND NEW.approved_by = OLD.approved_by AND NEW.approved_at = OLD.approved_at) THEN
    RAISE EXCEPTION 'an approved month cannot change';
  END IF;
  RETURN NEW;
END $$
"""

ADD_ONLY = "SELECT, INSERT"
CHANGE = "SELECT, INSERT, UPDATE"
REMOVE = "SELECT, INSERT, UPDATE, DELETE"
GRANTS = {
    "hr_settings": CHANGE,
    "staff": CHANGE,
    "staff_private": CHANGE,
    "staff_corrections": CHANGE,
    "staff_documents": REMOVE,
    "leave_types": CHANGE,
    "leave_requests_staff": CHANGE,
    "leave_entries": ADD_ONLY,
    "staff_days": CHANGE,
    "staff_day_changes": CHANGE,
    "attendance_months": ADD_ONLY,
    "salary_parts": CHANGE,
    "salaries": ADD_ONLY,
    "rate_sets": ADD_ONLY,
    "advances": CHANGE,
    "payroll_months": CHANGE,
    "month_inputs": REMOVE,
    "slips": REMOVE,
    "letters": ADD_ONLY,
}


def upgrade() -> None:
    run(TABLES)
    for table, grant in GRANTS.items():
        protect(table, grant)
    op.execute(LOCK_LINES)
    op.execute(LOCK_MONTH)
    for table in ("slips", "month_inputs"):
        op.execute(
            f"CREATE TRIGGER {table}_locked BEFORE INSERT OR UPDATE OR DELETE ON {table}"
            " FOR EACH ROW EXECUTE FUNCTION refuse_locked_month()"
        )
    op.execute(
        "CREATE TRIGGER payroll_months_locked BEFORE UPDATE ON payroll_months"
        " FOR EACH ROW WHEN (OLD.status <> 'draft') EXECUTE FUNCTION refuse_month_change()"
    )


def downgrade() -> None:
    for table in reversed(GRANTS):
        run(f"DROP TABLE {table}")
    op.execute("DROP FUNCTION refuse_locked_month")
    op.execute("DROP FUNCTION refuse_month_change")
