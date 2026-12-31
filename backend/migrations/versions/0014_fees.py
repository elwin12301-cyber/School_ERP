"""Fee plans, accounts, receipts, requests and day closings."""

from helpers import protect, run

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None

TABLES = """
CREATE TABLE fee_settings (
  school_id UUID NOT NULL,
  receipt_prefix TEXT NOT NULL,
  next_receipt INTEGER NOT NULL,
  cheque_return_charge BIGINT,
  late_grace INTEGER,
  late_per TEXT,
  late_amount BIGINT,
  late_maximum BIGINT,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_fee_settings PRIMARY KEY (school_id),
  CONSTRAINT fk_fee_settings_organization_id_school_id FOREIGN KEY(organization_id,
    school_id) REFERENCES schools (organization_id, id),
  CONSTRAINT ck_fee_settings_late_per CHECK (late_per IN ('once','day')),
  CONSTRAINT ck_fee_settings_late_rule CHECK ((late_amount IS NULL) = (late_grace IS NULL)
    AND (late_amount IS NULL) = (late_per IS NULL))
);
CREATE TABLE fee_heads (
  school_id UUID NOT NULL,
  name TEXT NOT NULL,
  applies_to TEXT NOT NULL,
  status TEXT NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_fee_heads PRIMARY KEY (id),
  CONSTRAINT uq_fee_heads_organization_id_school_id_id UNIQUE (organization_id, school_id, id),
  CONSTRAINT uq_fee_heads_name UNIQUE (organization_id, school_id, name),
  CONSTRAINT fk_fee_heads_organization_id_school_id FOREIGN KEY(organization_id, school_id)
    REFERENCES schools (organization_id, id),
  CONSTRAINT ck_fee_heads_applies_to CHECK (applies_to IN ('everyone','new_students','optional')),
  CONSTRAINT ck_fee_heads_status CHECK (status IN ('active','inactive'))
);
CREATE TABLE fee_plans (
  year_id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_fee_plans PRIMARY KEY (year_id),
  CONSTRAINT fk_fee_plans_organization_id_year_id FOREIGN KEY(organization_id, year_id)
    REFERENCES academic_years (organization_id, id)
);
CREATE TABLE fee_instalments (
  school_id UUID NOT NULL,
  year_id UUID NOT NULL,
  name TEXT NOT NULL,
  due_on DATE NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_fee_instalments PRIMARY KEY (id),
  CONSTRAINT uq_fee_instalments_organization_id_year_id_id UNIQUE (organization_id, year_id, id),
  CONSTRAINT fk_fee_instalments_year FOREIGN KEY(organization_id, school_id, year_id)
    REFERENCES academic_years (organization_id, school_id, id)
);
CREATE TABLE fee_amounts (
  class_id UUID NOT NULL,
  fee_head_id UUID NOT NULL,
  instalment_id UUID NOT NULL,
  school_id UUID NOT NULL,
  year_id UUID NOT NULL,
  amount BIGINT NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_fee_amounts PRIMARY KEY (class_id, fee_head_id, instalment_id),
  CONSTRAINT fk_fee_amounts_class FOREIGN KEY(organization_id, school_id, class_id)
    REFERENCES classes (organization_id, school_id, id),
  CONSTRAINT fk_fee_amounts_head FOREIGN KEY(organization_id, school_id, fee_head_id)
    REFERENCES fee_heads (organization_id, school_id, id),
  CONSTRAINT fk_fee_amounts_instalment FOREIGN KEY(organization_id, year_id, instalment_id)
    REFERENCES fee_instalments (organization_id, year_id, id),
  CONSTRAINT ck_fee_amounts_amount CHECK (amount > 0)
);
CREATE TABLE concession_kinds (
  school_id UUID NOT NULL,
  name TEXT NOT NULL,
  status TEXT NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_concession_kinds PRIMARY KEY (id),
  CONSTRAINT uq_concession_kinds_organization_id_school_id_id UNIQUE (organization_id,
    school_id, id),
  CONSTRAINT uq_concession_kinds_name UNIQUE (organization_id, school_id, name),
  CONSTRAINT fk_concession_kinds_organization_id_school_id FOREIGN KEY(organization_id,
    school_id) REFERENCES schools (organization_id, id),
  CONSTRAINT ck_concession_kinds_status CHECK (status IN ('active','inactive'))
);
CREATE TABLE optional_fees (
  student_id UUID NOT NULL,
  year_id UUID NOT NULL,
  fee_head_id UUID NOT NULL,
  school_id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_optional_fees PRIMARY KEY (student_id, year_id, fee_head_id),
  CONSTRAINT fk_optional_fees_organization_id_student_id FOREIGN KEY(organization_id,
    student_id) REFERENCES students (organization_id, id),
  CONSTRAINT fk_optional_fees_year FOREIGN KEY(organization_id, school_id, year_id)
    REFERENCES academic_years (organization_id, school_id, id),
  CONSTRAINT fk_optional_fees_head FOREIGN KEY(organization_id, school_id, fee_head_id)
    REFERENCES fee_heads (organization_id, school_id, id)
);
CREATE TABLE fee_requests (
  school_id UUID NOT NULL,
  campus_id UUID NOT NULL,
  student_id UUID NOT NULL,
  kind TEXT NOT NULL,
  status TEXT NOT NULL,
  concession_kind_id UUID,
  details JSONB NOT NULL,
  amount BIGINT,
  entry_id UUID,
  method TEXT,
  reference TEXT,
  reason TEXT NOT NULL,
  asked_by UUID NOT NULL,
  decided_by UUID,
  decided_at TIMESTAMP WITH TIME ZONE,
  note TEXT,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_fee_requests PRIMARY KEY (id),
  CONSTRAINT uq_fee_requests_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT fk_fee_requests_organization_id_student_id FOREIGN KEY(organization_id,
    student_id) REFERENCES students (organization_id, id),
  CONSTRAINT fk_fee_requests_campus FOREIGN KEY(organization_id, school_id, campus_id)
    REFERENCES campuses (organization_id, school_id, id),
  CONSTRAINT fk_fee_requests_kind FOREIGN KEY(organization_id, school_id,
    concession_kind_id) REFERENCES concession_kinds (organization_id, school_id, id),
  CONSTRAINT fk_fee_requests_organization_id_asked_by FOREIGN KEY(organization_id, asked_by)
    REFERENCES users (organization_id, id),
  CONSTRAINT fk_fee_requests_organization_id_decided_by FOREIGN KEY(organization_id,
    decided_by) REFERENCES users (organization_id, id),
  CONSTRAINT ck_fee_requests_kind CHECK (kind IN ('concession','reversal','refund')),
  CONSTRAINT ck_fee_requests_status CHECK (status IN
    ('waiting','approved','refused','withdrawn')),
  CONSTRAINT ck_fee_requests_second_person CHECK (decided_by <> asked_by),
  CONSTRAINT ck_fee_requests_decided CHECK (status NOT IN ('approved','refused') OR
    decided_by IS NOT NULL),
  CONSTRAINT ck_fee_requests_method CHECK (method IN
    ('cash','cheque','upi','card_machine','bank_transfer'))
);
CREATE INDEX ix_fee_requests_school ON fee_requests (organization_id, school_id, status);
CREATE INDEX ix_fee_requests_student ON fee_requests (organization_id, student_id);
CREATE TABLE concession_grants (
  school_id UUID NOT NULL,
  student_id UUID NOT NULL,
  year_id UUID NOT NULL,
  fee_head_id UUID NOT NULL,
  request_id UUID NOT NULL,
  percent INTEGER,
  amount BIGINT,
  until DATE,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_concession_grants PRIMARY KEY (id),
  CONSTRAINT fk_concession_grants_organization_id_student_id FOREIGN KEY(organization_id,
    student_id) REFERENCES students (organization_id, id),
  CONSTRAINT fk_concession_grants_organization_id_request_id FOREIGN KEY(organization_id,
    request_id) REFERENCES fee_requests (organization_id, id),
  CONSTRAINT fk_concession_grants_year FOREIGN KEY(organization_id, school_id, year_id)
    REFERENCES academic_years (organization_id, school_id, id),
  CONSTRAINT fk_concession_grants_head FOREIGN KEY(organization_id, school_id, fee_head_id)
    REFERENCES fee_heads (organization_id, school_id, id),
  CONSTRAINT ck_concession_grants_size CHECK ((percent IS NULL) <> (amount IS NULL))
);
CREATE INDEX ix_concession_grants_student ON concession_grants (organization_id, student_id);
CREATE TABLE fee_entries (
  school_id UUID NOT NULL,
  campus_id UUID NOT NULL,
  student_id UUID NOT NULL,
  kind TEXT NOT NULL,
  amount BIGINT NOT NULL,
  "on" DATE NOT NULL,
  fee_head_id UUID,
  year_id UUID,
  class_id UUID,
  instalment_id UUID,
  due_on DATE,
  attempt INTEGER DEFAULT '0' NOT NULL,
  charge_id UUID,
  reverses_id UUID,
  method TEXT,
  reference TEXT,
  instrument_date DATE,
  bank TEXT,
  payer TEXT,
  received_on DATE,
  collector_id UUID,
  request_id UUID,
  reason TEXT,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  recorded_by UUID NOT NULL,
  recorded_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_fee_entries PRIMARY KEY (id),
  CONSTRAINT uq_fee_entries_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_fee_entries_organization_id_school_id_student_id_id UNIQUE (organization_id,
    school_id, student_id, id),
  CONSTRAINT uq_fee_entries_reverses UNIQUE (organization_id, reverses_id),
  CONSTRAINT fk_fee_entries_organization_id_student_id FOREIGN KEY(organization_id,
    student_id) REFERENCES students (organization_id, id),
  CONSTRAINT fk_fee_entries_campus FOREIGN KEY(organization_id, school_id, campus_id)
    REFERENCES campuses (organization_id, school_id, id),
  CONSTRAINT fk_fee_entries_head FOREIGN KEY(organization_id, school_id, fee_head_id)
    REFERENCES fee_heads (organization_id, school_id, id),
  CONSTRAINT fk_fee_entries_year FOREIGN KEY(organization_id, school_id, year_id) REFERENCES
    academic_years (organization_id, school_id, id),
  CONSTRAINT fk_fee_entries_class FOREIGN KEY(organization_id, school_id, class_id)
    REFERENCES classes (organization_id, school_id, id),
  CONSTRAINT fk_fee_entries_instalment FOREIGN KEY(organization_id, year_id, instalment_id)
    REFERENCES fee_instalments (organization_id, year_id, id),
  CONSTRAINT fk_fee_entries_charge FOREIGN KEY(organization_id, school_id, student_id,
    charge_id) REFERENCES fee_entries (organization_id, school_id, student_id, id),
  CONSTRAINT fk_fee_entries_reverses FOREIGN KEY(organization_id, school_id, student_id,
    reverses_id) REFERENCES fee_entries (organization_id, school_id, student_id, id),
  CONSTRAINT fk_fee_entries_organization_id_request_id FOREIGN KEY(organization_id,
    request_id) REFERENCES fee_requests (organization_id, id),
  CONSTRAINT fk_fee_entries_organization_id_collector_id FOREIGN KEY(organization_id,
    collector_id) REFERENCES users (organization_id, id),
  CONSTRAINT fk_fee_entries_organization_id_recorded_by FOREIGN KEY(organization_id,
    recorded_by) REFERENCES users (organization_id, id),
  CONSTRAINT ck_fee_entries_amount CHECK ((kind IN ('charge','late_fee','refund') AND amount
    > 0) OR (kind IN ('concession','payment') AND amount < 0) OR (kind = 'reversal' AND
    amount <> 0)),
  CONSTRAINT ck_fee_entries_reversal CHECK ((kind = 'reversal') = (reverses_id IS NOT NULL)),
  CONSTRAINT ck_fee_entries_charge CHECK (kind NOT IN ('concession','late_fee') OR charge_id
    IS NOT NULL),
  CONSTRAINT ck_fee_entries_money CHECK (kind NOT IN ('payment','refund') OR (method IS NOT
    NULL AND collector_id IS NOT NULL)),
  CONSTRAINT ck_fee_entries_method CHECK (method IN
    ('cash','cheque','upi','card_machine','bank_transfer'))
);
CREATE INDEX ix_fee_entries_charge ON fee_entries (organization_id, charge_id) WHERE charge_id
  IS NOT NULL;
CREATE INDEX ix_fee_entries_day ON fee_entries (organization_id, school_id, "on");
CREATE UNIQUE INDEX uq_fee_entries_charge ON fee_entries (organization_id, school_id,
  student_id, fee_head_id, instalment_id, attempt) WHERE kind = 'charge' AND instalment_id IS
  NOT NULL;
CREATE TABLE fee_allocations (
  school_id UUID NOT NULL,
  student_id UUID NOT NULL,
  payment_id UUID NOT NULL,
  charge_id UUID NOT NULL,
  amount BIGINT NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  recorded_by UUID NOT NULL,
  recorded_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_fee_allocations PRIMARY KEY (id),
  CONSTRAINT fk_fee_allocations_payment FOREIGN KEY(organization_id, school_id, student_id,
    payment_id) REFERENCES fee_entries (organization_id, school_id, student_id, id),
  CONSTRAINT fk_fee_allocations_charge FOREIGN KEY(organization_id, school_id, student_id,
    charge_id) REFERENCES fee_entries (organization_id, school_id, student_id, id),
  CONSTRAINT fk_fee_allocations_organization_id_recorded_by FOREIGN KEY(organization_id,
    recorded_by) REFERENCES users (organization_id, id),
  CONSTRAINT ck_fee_allocations_amount CHECK (amount <> 0)
);
CREATE INDEX ix_fee_allocations_charge ON fee_allocations (organization_id, charge_id);
CREATE INDEX ix_fee_allocations_payment ON fee_allocations (organization_id, payment_id);
CREATE INDEX ix_fee_allocations_student ON fee_allocations (organization_id, student_id);
CREATE TABLE receipts (
  school_id UUID NOT NULL,
  student_id UUID NOT NULL,
  payment_id UUID NOT NULL,
  batch_id UUID NOT NULL,
  position INTEGER NOT NULL,
  number TEXT NOT NULL,
  content JSONB NOT NULL,
  late_left_out BIGINT DEFAULT '0' NOT NULL,
  late_reason TEXT,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  recorded_by UUID NOT NULL,
  recorded_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_receipts PRIMARY KEY (id),
  CONSTRAINT uq_receipts_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_receipts_position UNIQUE (organization_id, school_id, position),
  CONSTRAINT uq_receipts_payment UNIQUE (organization_id, payment_id),
  CONSTRAINT fk_receipts_payment FOREIGN KEY(organization_id, school_id, student_id,
    payment_id) REFERENCES fee_entries (organization_id, school_id, student_id, id),
  CONSTRAINT fk_receipts_organization_id_recorded_by FOREIGN KEY(organization_id,
    recorded_by) REFERENCES users (organization_id, id)
);
CREATE INDEX ix_receipts_batch ON receipts (organization_id, batch_id);
CREATE TABLE receipt_prints (
  receipt_id UUID NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  recorded_by UUID NOT NULL,
  recorded_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_receipt_prints PRIMARY KEY (id),
  CONSTRAINT fk_receipt_prints_organization_id_receipt_id FOREIGN KEY(organization_id,
    receipt_id) REFERENCES receipts (organization_id, id),
  CONSTRAINT fk_receipt_prints_organization_id_recorded_by FOREIGN KEY(organization_id,
    recorded_by) REFERENCES users (organization_id, id)
);
CREATE INDEX ix_receipt_prints_receipt ON receipt_prints (organization_id, receipt_id);
CREATE TABLE cheque_results (
  payment_id UUID NOT NULL,
  result TEXT NOT NULL,
  "on" DATE NOT NULL,
  note TEXT,
  organization_id UUID NOT NULL,
  recorded_by UUID NOT NULL,
  recorded_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_cheque_results PRIMARY KEY (payment_id),
  CONSTRAINT fk_cheque_results_organization_id_payment_id FOREIGN KEY(organization_id,
    payment_id) REFERENCES fee_entries (organization_id, id),
  CONSTRAINT fk_cheque_results_organization_id_recorded_by FOREIGN KEY(organization_id,
    recorded_by) REFERENCES users (organization_id, id),
  CONSTRAINT ck_cheque_results_result CHECK (result IN ('cleared','returned'))
);
CREATE TABLE fee_follow_ups (
  school_id UUID NOT NULL,
  student_id UUID NOT NULL,
  result TEXT NOT NULL,
  note TEXT,
  promised_on DATE,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  recorded_by UUID NOT NULL,
  recorded_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_fee_follow_ups PRIMARY KEY (id),
  CONSTRAINT fk_fee_follow_ups_organization_id_student_id FOREIGN KEY(organization_id,
    student_id) REFERENCES students (organization_id, id),
  CONSTRAINT fk_fee_follow_ups_organization_id_school_id FOREIGN KEY(organization_id,
    school_id) REFERENCES schools (organization_id, id),
  CONSTRAINT fk_fee_follow_ups_organization_id_recorded_by FOREIGN KEY(organization_id,
    recorded_by) REFERENCES users (organization_id, id),
  CONSTRAINT ck_fee_follow_ups_result CHECK (result IN ('reached','not_reached','wrong_number'))
);
CREATE INDEX ix_fee_follow_ups_student ON fee_follow_ups (organization_id, student_id);
CREATE TABLE day_closings (
  school_id UUID NOT NULL,
  "on" DATE NOT NULL,
  expected JSONB NOT NULL,
  expected_cash BIGINT NOT NULL,
  counted_cash BIGINT NOT NULL,
  note TEXT,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  recorded_by UUID NOT NULL,
  recorded_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_day_closings PRIMARY KEY (id),
  CONSTRAINT uq_day_closings_day UNIQUE (organization_id, school_id, recorded_by, "on"),
  CONSTRAINT fk_day_closings_organization_id_school_id FOREIGN KEY(organization_id,
    school_id) REFERENCES schools (organization_id, id),
  CONSTRAINT fk_day_closings_organization_id_recorded_by FOREIGN KEY(organization_id,
    recorded_by) REFERENCES users (organization_id, id)
);
ALTER TABLE fee_requests ADD CONSTRAINT fk_fee_requests_organization_id_entry_id
  FOREIGN KEY (organization_id, entry_id) REFERENCES fee_entries (organization_id, id);
"""


def upgrade() -> None:
    run(TABLES)
    for table in (
        "fee_settings",
        "fee_heads",
        "fee_plans",
        "fee_instalments",
        "fee_amounts",
        "concession_kinds",
        "optional_fees",
        "concession_grants",
    ):
        protect(table, "SELECT, INSERT, UPDATE, DELETE")
    protect("fee_requests", "SELECT, INSERT, UPDATE")
    # The past cannot be rewritten, not even by a mistake in the program (research R2).
    for table in (
        "fee_entries",
        "fee_allocations",
        "receipts",
        "receipt_prints",
        "cheque_results",
        "fee_follow_ups",
        "day_closings",
    ):
        protect(table, "SELECT, INSERT")
