"""Passwords, authenticators, recovery codes and emailed tokens."""

from helpers import protect, run

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    run("""
CREATE TABLE password_credentials (
  organization_id uuid NOT NULL,
  user_id uuid NOT NULL,
  hash text NOT NULL,
  must_change boolean NOT NULL,
  expires_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT pk_password_credentials PRIMARY KEY (organization_id, user_id),
  CONSTRAINT fk_password_credentials_organization_id_user_id
    FOREIGN KEY (organization_id, user_id) REFERENCES users (organization_id, id)
);
CREATE TABLE totp_credentials (
  organization_id uuid NOT NULL,
  user_id uuid NOT NULL,
  encrypted_secret bytea,
  pending_secret bytea,
  confirmed_at timestamptz,
  last_used_step integer,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT pk_totp_credentials PRIMARY KEY (organization_id, user_id),
  CONSTRAINT fk_totp_credentials_organization_id_user_id
    FOREIGN KEY (organization_id, user_id) REFERENCES users (organization_id, id)
);
CREATE TABLE recovery_codes (
  id uuid CONSTRAINT pk_recovery_codes PRIMARY KEY,
  organization_id uuid NOT NULL,
  user_id uuid NOT NULL,
  code_hash bytea NOT NULL,
  used_at timestamptz,
  CONSTRAINT fk_recovery_codes_organization_id_user_id
    FOREIGN KEY (organization_id, user_id) REFERENCES users (organization_id, id)
);
CREATE INDEX ix_recovery_codes_user ON recovery_codes (organization_id, user_id);
CREATE TABLE user_tokens (
  id uuid CONSTRAINT pk_user_tokens PRIMARY KEY,
  organization_id uuid NOT NULL,
  user_id uuid NOT NULL,
  purpose text NOT NULL CONSTRAINT ck_user_tokens_purpose
    CHECK (purpose IN ('invitation','password_reset','email_verification')),
  token_hash bytea NOT NULL CONSTRAINT uq_user_tokens_token_hash UNIQUE,
  email text,
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL,
  used_at timestamptz,
  revoked_at timestamptz,
  CONSTRAINT fk_user_tokens_organization_id_user_id
    FOREIGN KEY (organization_id, user_id) REFERENCES users (organization_id, id)
);
CREATE INDEX ix_user_tokens_user ON user_tokens (organization_id, user_id, purpose)
""")
    protect("password_credentials", "SELECT, INSERT, UPDATE, DELETE")
    protect(
        "totp_credentials",
        "SELECT, INSERT, UPDATE, DELETE",
        "SELECT (organization_id, user_id, confirmed_at), DELETE",
    )
    protect(
        "recovery_codes",
        "SELECT, INSERT, UPDATE, DELETE",
        "SELECT (organization_id, user_id), DELETE",
    )
    protect("user_tokens", "SELECT, INSERT, UPDATE, DELETE")
