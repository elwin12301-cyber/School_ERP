"""Applicants pay online too (admissions, research R5).

An attempt belongs to a student or to an application. The payment of an applicant gets its student
and entry once, when the child is admitted, and never changes again.
"""

from alembic import op
from helpers import run

revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None

CHANGES = """
ALTER TABLE payment_attempts ALTER COLUMN student_id DROP NOT NULL;
ALTER TABLE payment_attempts ALTER COLUMN user_id DROP NOT NULL;
ALTER TABLE payment_attempts ADD COLUMN application_id UUID;
ALTER TABLE payment_attempts ADD CONSTRAINT fk_payment_attempts_organization_id_application_id
  FOREIGN KEY (organization_id, application_id) REFERENCES applications (organization_id, id);
ALTER TABLE payment_attempts ADD CONSTRAINT ck_payment_attempts_payer CHECK (
  (student_id IS NULL) <> (application_id IS NULL) AND (user_id IS NULL) = (student_id IS NULL));
CREATE INDEX ix_payment_attempts_application ON payment_attempts (organization_id, application_id);
ALTER TABLE online_payments ALTER COLUMN student_id DROP NOT NULL;
ALTER TABLE online_payments ALTER COLUMN entry_id DROP NOT NULL;
ALTER TABLE online_payments ADD COLUMN application_id UUID;
ALTER TABLE online_payments ADD COLUMN applicant_money_id UUID;
ALTER TABLE online_payments ADD CONSTRAINT fk_online_payments_organization_id_application_id
  FOREIGN KEY (organization_id, application_id) REFERENCES applications (organization_id, id);
ALTER TABLE online_payments ADD CONSTRAINT fk_online_payments_organization_id_applicant_money_id
  FOREIGN KEY (organization_id, applicant_money_id)
  REFERENCES applicant_money (organization_id, id);
ALTER TABLE online_payments ADD CONSTRAINT uq_online_payments_money
  UNIQUE (organization_id, applicant_money_id);
ALTER TABLE online_payments ADD CONSTRAINT ck_online_payments_applicant CHECK (
  (application_id IS NULL) = (applicant_money_id IS NULL));
ALTER TABLE online_payments ADD CONSTRAINT ck_online_payments_entry CHECK (
  (student_id IS NULL) = (entry_id IS NULL)
  AND (application_id IS NOT NULL OR entry_id IS NOT NULL));
ALTER TABLE applicant_refunds ADD CONSTRAINT uq_applicant_refunds_id UNIQUE (organization_id, id);
ALTER TABLE online_refunds ALTER COLUMN entry_id DROP NOT NULL;
ALTER TABLE online_refunds ADD COLUMN applicant_refund_id UUID;
ALTER TABLE online_refunds ADD CONSTRAINT fk_online_refunds_organization_id_applicant_refund_id
  FOREIGN KEY (organization_id, applicant_refund_id)
  REFERENCES applicant_refunds (organization_id, id);
ALTER TABLE online_refunds ADD CONSTRAINT uq_online_refunds_applicant
  UNIQUE (organization_id, applicant_refund_id);
ALTER TABLE online_refunds DROP CONSTRAINT ck_online_refunds_request;
ALTER TABLE online_refunds ADD CONSTRAINT ck_online_refunds_request CHECK (
  kind = 'chargeback' OR request_id IS NOT NULL OR applicant_refund_id IS NOT NULL);
ALTER TABLE online_refunds ADD CONSTRAINT ck_online_refunds_entry CHECK (
  (entry_id IS NULL) = (applicant_refund_id IS NOT NULL))
"""


def upgrade() -> None:
    run(CHANGES)
    # The only change that a payment may ever see: once, and only these two columns.
    op.execute("GRANT UPDATE (student_id, entry_id) ON online_payments TO erp_app")
    op.execute(
        "CREATE TRIGGER online_payments_carried BEFORE UPDATE ON online_payments FOR EACH ROW"
        " WHEN (OLD.entry_id IS NOT NULL) EXECUTE FUNCTION refuse_change()"
    )
