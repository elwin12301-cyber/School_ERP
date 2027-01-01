"""Online payments (feature 007).

Entries of an account may have no recording person, but only when the answer of a payment provider
caused them. A confirmed payment never changes.
"""

from alembic import op
from helpers import protect, run

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None

CHANGES = """
ALTER TABLE fee_entries ALTER COLUMN recorded_by DROP NOT NULL;
ALTER TABLE fee_entries ADD COLUMN from_provider BOOLEAN DEFAULT 'false' NOT NULL;
ALTER TABLE fee_entries ADD COLUMN paid_at TIMESTAMP WITH TIME ZONE;
ALTER TABLE fee_entries DROP CONSTRAINT ck_fee_entries_method;
ALTER TABLE fee_entries ADD CONSTRAINT ck_fee_entries_method CHECK (method IN
  ('cash','cheque','upi','card_machine','bank_transfer','online'));
ALTER TABLE fee_entries DROP CONSTRAINT ck_fee_entries_money;
ALTER TABLE fee_entries ADD CONSTRAINT ck_fee_entries_money CHECK (
  kind NOT IN ('payment','refund') OR (method IS NOT NULL
  AND (collector_id IS NULL) = (method = 'online')));
ALTER TABLE fee_entries ADD CONSTRAINT ck_fee_entries_from_provider CHECK (
  NOT from_provider OR kind = 'reversal' OR method IS NOT DISTINCT FROM 'online');
ALTER TABLE fee_entries ADD CONSTRAINT ck_fee_entries_recorded_by CHECK (
  (recorded_by IS NULL) = from_provider);
ALTER TABLE fee_allocations ALTER COLUMN recorded_by DROP NOT NULL;
ALTER TABLE fee_allocations ADD COLUMN from_provider BOOLEAN DEFAULT 'false' NOT NULL;
ALTER TABLE fee_allocations ADD CONSTRAINT ck_fee_allocations_recorded_by CHECK (
  (recorded_by IS NULL) = from_provider);
ALTER TABLE receipts ALTER COLUMN recorded_by DROP NOT NULL;
ALTER TABLE receipts ADD COLUMN from_provider BOOLEAN DEFAULT 'false' NOT NULL;
ALTER TABLE receipts ADD CONSTRAINT ck_receipts_recorded_by CHECK (
  (recorded_by IS NULL) = from_provider);
ALTER TABLE fee_requests DROP CONSTRAINT ck_fee_requests_method;
ALTER TABLE fee_requests ADD CONSTRAINT ck_fee_requests_method CHECK (method IN
  ('cash','cheque','upi','card_machine','bank_transfer','online'));
ALTER TABLE fee_requests ADD CONSTRAINT ck_fee_requests_online CHECK (
  method IS DISTINCT FROM 'online' OR (kind = 'refund' AND entry_id IS NOT NULL))
"""

TABLES = """
CREATE TABLE payment_accounts (
  school_id UUID NOT NULL,
  provider TEXT NOT NULL,
  key_id TEXT NOT NULL,
  key_secret BYTEA NOT NULL,
  message_secret BYTEA NOT NULL,
  earlier_message_secret BYTEA,
  earlier_until TIMESTAMP WITH TIME ZONE,
  test BOOLEAN NOT NULL,
  status TEXT NOT NULL,
  checked_at TIMESTAMP WITH TIME ZONE,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_payment_accounts PRIMARY KEY (id),
  CONSTRAINT uq_payment_accounts_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_payment_accounts_organization_id_school_id_id UNIQUE (organization_id, school_id,
    id),
  CONSTRAINT fk_payment_accounts_organization_id_school_id FOREIGN KEY(organization_id, school_id)
    REFERENCES schools (organization_id, id),
  CONSTRAINT ck_payment_accounts_provider CHECK (provider IN ('razorpay','invented')),
  CONSTRAINT ck_payment_accounts_status CHECK (status IN ('unchecked','working','replaced')),
  CONSTRAINT ck_payment_accounts_earlier CHECK ((earlier_message_secret IS NULL) = (earlier_until
    IS NULL))
);
CREATE UNIQUE INDEX uq_payment_accounts_current ON payment_accounts (organization_id, school_id)
  WHERE status <> 'replaced';
CREATE TABLE payment_settings (
  school_id UUID NOT NULL,
  online BOOLEAN NOT NULL,
  part_payments BOOLEAN NOT NULL,
  lowest_amount BIGINT,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_payment_settings PRIMARY KEY (school_id),
  CONSTRAINT fk_payment_settings_organization_id_school_id FOREIGN KEY(organization_id, school_id)
    REFERENCES schools (organization_id, id),
  CONSTRAINT ck_payment_settings_lowest_amount CHECK (lowest_amount > 0)
);
CREATE TABLE payment_attempts (
  account_id UUID NOT NULL,
  school_id UUID NOT NULL,
  student_id UUID NOT NULL,
  user_id UUID NOT NULL,
  amount BIGINT NOT NULL,
  lines JSONB NOT NULL,
  status TEXT NOT NULL,
  order_id TEXT NOT NULL,
  started_at TIMESTAMP WITH TIME ZONE NOT NULL,
  tried BOOLEAN DEFAULT 'false' NOT NULL,
  checks INTEGER DEFAULT '0' NOT NULL,
  next_check_at TIMESTAMP WITH TIME ZONE,
  expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_payment_attempts PRIMARY KEY (id),
  CONSTRAINT uq_payment_attempts_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_payment_attempts_organization_id_account_id_id UNIQUE (organization_id,
    account_id, id),
  CONSTRAINT uq_payment_attempts_order UNIQUE (organization_id, account_id, order_id),
  CONSTRAINT fk_payment_attempts_account FOREIGN KEY(organization_id, school_id, account_id)
    REFERENCES payment_accounts (organization_id, school_id, id),
  CONSTRAINT fk_payment_attempts_organization_id_student_id FOREIGN KEY(organization_id,
    student_id) REFERENCES students (organization_id, id),
  CONSTRAINT fk_payment_attempts_organization_id_user_id FOREIGN KEY(organization_id, user_id)
    REFERENCES users (organization_id, id),
  CONSTRAINT ck_payment_attempts_amount CHECK (amount > 0),
  CONSTRAINT ck_payment_attempts_status CHECK (status IN
    ('started','confirmed','failed','expired'))
);
CREATE INDEX ix_payment_attempts_school ON payment_attempts (organization_id, school_id,
  started_at);
CREATE INDEX ix_payment_attempts_student ON payment_attempts (organization_id, student_id);
CREATE TABLE provider_messages (
  account_id UUID NOT NULL,
  event_id TEXT NOT NULL,
  kind TEXT NOT NULL,
  order_id TEXT,
  number TEXT,
  received_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  done_at TIMESTAMP WITH TIME ZONE,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_provider_messages PRIMARY KEY (id),
  CONSTRAINT uq_provider_messages_event UNIQUE (organization_id, account_id, event_id),
  CONSTRAINT fk_provider_messages_organization_id_account_id FOREIGN KEY(organization_id,
    account_id) REFERENCES payment_accounts (organization_id, id)
);
CREATE TABLE online_payments (
  attempt_id UUID NOT NULL,
  account_id UUID NOT NULL,
  school_id UUID NOT NULL,
  student_id UUID NOT NULL,
  provider_payment_id TEXT NOT NULL,
  entry_id UUID NOT NULL,
  amount BIGINT NOT NULL,
  way TEXT NOT NULL,
  paid_at TIMESTAMP WITH TIME ZONE NOT NULL,
  confirmed_at TIMESTAMP WITH TIME ZONE NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_online_payments PRIMARY KEY (id),
  CONSTRAINT uq_online_payments_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_online_payments_provider UNIQUE (organization_id, provider_payment_id),
  CONSTRAINT uq_online_payments_entry UNIQUE (organization_id, entry_id),
  CONSTRAINT fk_online_payments_attempt FOREIGN KEY(organization_id, account_id, attempt_id)
    REFERENCES payment_attempts (organization_id, account_id, id),
  CONSTRAINT fk_online_payments_entry FOREIGN KEY(organization_id, school_id, student_id,
    entry_id) REFERENCES fee_entries (organization_id, school_id, student_id, id),
  CONSTRAINT ck_online_payments_amount CHECK (amount > 0),
  CONSTRAINT ck_online_payments_way CHECK (way IN ('upi','card','net_banking','wallet','other'))
);
CREATE INDEX ix_online_payments_attempt ON online_payments (organization_id, attempt_id);
CREATE TABLE online_refunds (
  online_payment_id UUID NOT NULL,
  request_id UUID,
  kind TEXT NOT NULL,
  entry_id UUID NOT NULL,
  amount BIGINT NOT NULL,
  status TEXT NOT NULL,
  provider_refund_id TEXT,
  checks INTEGER DEFAULT '0' NOT NULL,
  sent_at TIMESTAMP WITH TIME ZONE,
  done_at TIMESTAMP WITH TIME ZONE,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_online_refunds PRIMARY KEY (id),
  CONSTRAINT uq_online_refunds_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_online_refunds_entry UNIQUE (organization_id, entry_id),
  CONSTRAINT uq_online_refunds_provider UNIQUE (organization_id, provider_refund_id),
  CONSTRAINT fk_online_refunds_organization_id_online_payment_id FOREIGN KEY(organization_id,
    online_payment_id) REFERENCES online_payments (organization_id, id),
  CONSTRAINT fk_online_refunds_organization_id_request_id FOREIGN KEY(organization_id, request_id)
    REFERENCES fee_requests (organization_id, id),
  CONSTRAINT fk_online_refunds_organization_id_entry_id FOREIGN KEY(organization_id, entry_id)
    REFERENCES fee_entries (organization_id, id),
  CONSTRAINT ck_online_refunds_amount CHECK (amount > 0),
  CONSTRAINT ck_online_refunds_kind CHECK (kind IN ('refund','chargeback')),
  CONSTRAINT ck_online_refunds_status CHECK (status IN ('sending','sent','done','refused')),
  CONSTRAINT ck_online_refunds_request CHECK (kind = 'chargeback' OR request_id IS NOT NULL)
);
CREATE INDEX ix_online_refunds_payment ON online_refunds (organization_id, online_payment_id);
CREATE TABLE settlements (
  account_id UUID NOT NULL,
  school_id UUID NOT NULL,
  provider_settlement_id TEXT NOT NULL,
  bank_reference TEXT,
  settled_on DATE NOT NULL,
  payments BIGINT NOT NULL,
  refunds BIGINT NOT NULL,
  charges BIGINT NOT NULL,
  tax BIGINT NOT NULL,
  amount BIGINT NOT NULL,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_settlements PRIMARY KEY (id),
  CONSTRAINT uq_settlements_organization_id_id UNIQUE (organization_id, id),
  CONSTRAINT uq_settlements_provider UNIQUE (organization_id, account_id, provider_settlement_id),
  CONSTRAINT fk_settlements_account FOREIGN KEY(organization_id, school_id, account_id) REFERENCES
    payment_accounts (organization_id, school_id, id)
);
CREATE INDEX ix_settlements_school ON settlements (organization_id, school_id, settled_on);
CREATE TABLE settlement_lines (
  settlement_id UUID NOT NULL,
  kind TEXT NOT NULL,
  provider_number TEXT NOT NULL,
  amount BIGINT NOT NULL,
  charge BIGINT NOT NULL,
  tax BIGINT NOT NULL,
  online_payment_id UUID,
  online_refund_id UUID,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  CONSTRAINT pk_settlement_lines PRIMARY KEY (id),
  CONSTRAINT uq_settlement_lines_number UNIQUE (organization_id, settlement_id, kind,
    provider_number),
  CONSTRAINT fk_settlement_lines_organization_id_settlement_id FOREIGN KEY(organization_id,
    settlement_id) REFERENCES settlements (organization_id, id),
  CONSTRAINT fk_settlement_lines_organization_id_online_payment_id FOREIGN KEY(organization_id,
    online_payment_id) REFERENCES online_payments (organization_id, id),
  CONSTRAINT fk_settlement_lines_organization_id_online_refund_id FOREIGN KEY(organization_id,
    online_refund_id) REFERENCES online_refunds (organization_id, id),
  CONSTRAINT ck_settlement_lines_kind CHECK (kind IN ('payment','refund','other'))
);
CREATE INDEX ix_settlement_lines_payment ON settlement_lines (organization_id, online_payment_id);
CREATE TABLE payment_problems (
  account_id UUID NOT NULL,
  school_id UUID NOT NULL,
  kind TEXT NOT NULL,
  attempt_id UUID,
  provider_number TEXT NOT NULL,
  amount BIGINT,
  found_at TIMESTAMP WITH TIME ZONE NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  done_by UUID,
  done_at TIMESTAMP WITH TIME ZONE,
  id UUID NOT NULL,
  organization_id UUID NOT NULL,
  version INTEGER DEFAULT '1' NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  CONSTRAINT pk_payment_problems PRIMARY KEY (id),
  CONSTRAINT fk_payment_problems_account FOREIGN KEY(organization_id, school_id, account_id)
    REFERENCES payment_accounts (organization_id, school_id, id),
  CONSTRAINT fk_payment_problems_organization_id_attempt_id FOREIGN KEY(organization_id,
    attempt_id) REFERENCES payment_attempts (organization_id, id),
  CONSTRAINT fk_payment_problems_organization_id_done_by FOREIGN KEY(organization_id, done_by)
    REFERENCES users (organization_id, id),
  CONSTRAINT ck_payment_problems_kind CHECK (kind IN
    ('not_in_accounts','not_settled','other_amount','unknown_line','chargeback','refund_refused')),
  CONSTRAINT ck_payment_problems_status CHECK (status IN ('open','done')),
  CONSTRAINT ck_payment_problems_done CHECK (status = 'open' OR (note IS NOT NULL AND done_by IS
    NOT NULL))
);
CREATE INDEX ix_payment_problems_school ON payment_problems (organization_id, school_id, status);
CREATE UNIQUE INDEX uq_payment_problems_open ON payment_problems (organization_id, account_id,
  kind, provider_number) WHERE status = 'open';
"""


def upgrade() -> None:
    run(CHANGES)
    run(TABLES)
    for table in (
        "payment_accounts",
        "payment_settings",
        "payment_attempts",
        "provider_messages",
        "online_refunds",
        "settlements",
        "settlement_lines",
        "payment_problems",
    ):
        protect(table, "SELECT, INSERT, UPDATE")
    protect("online_payments", "SELECT, INSERT")
    op.execute(
        "CREATE TRIGGER payment_attempts_confirmed BEFORE UPDATE ON payment_attempts FOR EACH ROW"
        " WHEN (OLD.status = 'confirmed') EXECUTE FUNCTION refuse_change()"
    )
