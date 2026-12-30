"""Google links and short-lived Google journeys."""

from helpers import protect, run

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    run("""
CREATE TABLE google_links (
  organization_id uuid NOT NULL,
  user_id uuid NOT NULL,
  google_sub text NOT NULL,
  email_at_link text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT pk_google_links PRIMARY KEY (organization_id, user_id),
  CONSTRAINT uq_google_links_organization_id_google_sub UNIQUE (organization_id, google_sub),
  CONSTRAINT fk_google_links_organization_id_user_id
    FOREIGN KEY (organization_id, user_id) REFERENCES users (organization_id, id)
);
CREATE TABLE google_flows (
  id uuid CONSTRAINT pk_google_flows PRIMARY KEY,
  organization_id uuid NOT NULL
    CONSTRAINT fk_google_flows_organization_id REFERENCES organizations (id),
  user_id uuid,
  session_id uuid,
  invitation_hash bytea,
  purpose text NOT NULL CONSTRAINT ck_google_flows_purpose
    CHECK (purpose IN ('sign_in','link','reauthenticate','accept_invitation')),
  state_hash bytea NOT NULL CONSTRAINT uq_google_flows_state_hash UNIQUE,
  browser_hash bytea NOT NULL,
  encrypted_verifier bytea NOT NULL,
  nonce text NOT NULL,
  handoff_hash bytea CONSTRAINT uq_google_flows_handoff_hash UNIQUE,
  verified_claims jsonb,
  expires_at timestamptz NOT NULL,
  returned_at timestamptz,
  used_at timestamptz,
  CONSTRAINT fk_google_flows_organization_id_user_id
    FOREIGN KEY (organization_id, user_id) REFERENCES users (organization_id, id)
)
""")
    protect("google_links", "SELECT, INSERT, UPDATE, DELETE")
    protect("google_flows", "SELECT, INSERT, UPDATE, DELETE")
