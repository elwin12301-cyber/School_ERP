"""Sign-in attempts, for guessing limits and recent sign-in history."""

from helpers import protect, run

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    run("""
CREATE TABLE sign_in_attempts (
  id uuid CONSTRAINT pk_sign_in_attempts PRIMARY KEY,
  organization_id uuid NOT NULL
    CONSTRAINT fk_sign_in_attempts_organization_id REFERENCES organizations (id),
  identifier_hash bytea NOT NULL,
  user_id uuid,
  ip_address text NOT NULL,
  device_label text NOT NULL,
  succeeded boolean NOT NULL,
  created_at timestamptz NOT NULL,
  CONSTRAINT fk_sign_in_attempts_organization_id_user_id
    FOREIGN KEY (organization_id, user_id) REFERENCES users (organization_id, id)
);
CREATE INDEX ix_sign_in_attempts_identifier
  ON sign_in_attempts (organization_id, identifier_hash, created_at);
CREATE INDEX ix_sign_in_attempts_ip ON sign_in_attempts (organization_id, ip_address, created_at);
CREATE INDEX ix_sign_in_attempts_user ON sign_in_attempts (organization_id, user_id, created_at)
""")
    protect("sign_in_attempts", "SELECT, INSERT, DELETE")
