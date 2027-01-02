"""Money of applicants, and the mark of an entry that was carried over from it (research R4)."""

from alembic import op
from helpers import protect, run

revision = "0025"
down_revision = "0024"
branch_labels = None
depends_on = None

TABLES = """
CREATE TABLE applicant_money (
  id UUID NOT NULL,
  organization_id UUID NOT NULL REFERENCES organizations (id),
  school_id UUID NOT NULL,
  campus_id UUID NOT NULL,
  application_id UUID NOT NULL,
  kind VARCHAR NOT NULL CHECK (kind IN ('application','admission')),
  amount BIGINT NOT NULL CHECK (amount > 0),
  method VARCHAR NOT NULL CHECK (method IN ('cash','cheque','upi','card_machine','bank_transfer',
    'online')),
  reference VARCHAR,
  "on" DATE NOT NULL,
  collector_id UUID,
  recorded_by UUID,
  recorded_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  from_provider BOOLEAN DEFAULT false NOT NULL,
  position INTEGER NOT NULL,
  number VARCHAR NOT NULL,
  content JSONB NOT NULL,
  PRIMARY KEY (id),
  CONSTRAINT uq_applicant_money_id UNIQUE (organization_id, id),
  CONSTRAINT uq_applicant_money_position UNIQUE (organization_id, school_id, position),
  CONSTRAINT ck_applicant_money_recorded CHECK ((recorded_by IS NULL) = from_provider),
  CONSTRAINT fk_applicant_money_application FOREIGN KEY (organization_id, application_id)
    REFERENCES applications (organization_id, id),
  CONSTRAINT fk_applicant_money_collector FOREIGN KEY (organization_id, collector_id) REFERENCES
    users (organization_id, id)
);
CREATE INDEX ix_applicant_money_application ON applicant_money (organization_id, application_id);
CREATE INDEX ix_applicant_money_day ON applicant_money (school_id, "on");
CREATE TABLE applicant_refunds (
  id UUID NOT NULL,
  organization_id UUID NOT NULL REFERENCES organizations (id),
  school_id UUID NOT NULL,
  money_id UUID NOT NULL,
  amount BIGINT NOT NULL CHECK (amount > 0),
  method VARCHAR NOT NULL CHECK (method IN ('cash','cheque','upi','bank_transfer','online')),
  reason VARCHAR NOT NULL,
  status VARCHAR NOT NULL CHECK (status IN ('waiting','approved','refused','withdrawn')),
  asked_by UUID NOT NULL,
  decided_by UUID,
  decided_on DATE,
  note VARCHAR,
  version INTEGER DEFAULT 1 NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
  PRIMARY KEY (id),
  CONSTRAINT ck_applicant_refunds_two CHECK (decided_by <> asked_by),
  CONSTRAINT fk_applicant_refunds_money FOREIGN KEY (organization_id, money_id) REFERENCES
    applicant_money (organization_id, id),
  CONSTRAINT fk_applicant_refunds_asked FOREIGN KEY (organization_id, asked_by) REFERENCES users
    (organization_id, id),
  CONSTRAINT fk_applicant_refunds_decided FOREIGN KEY (organization_id, decided_by) REFERENCES
    users (organization_id, id)
);
ALTER TABLE fee_entries ADD COLUMN carried BOOLEAN DEFAULT false NOT NULL
"""


def upgrade() -> None:
    run(TABLES)
    protect("applicant_money", "SELECT, INSERT")
    protect("applicant_refunds", "SELECT, INSERT, UPDATE")


def downgrade() -> None:
    op.drop_column("fee_entries", "carried")
    run("DROP TABLE applicant_refunds;\nDROP TABLE applicant_money")
