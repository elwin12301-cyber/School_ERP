"""Devices a user has signed in from, for new-device notices."""

from helpers import protect, run

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    run("""
CREATE TABLE known_devices (
  id uuid CONSTRAINT pk_known_devices PRIMARY KEY,
  organization_id uuid NOT NULL,
  user_id uuid NOT NULL,
  device_hash bytea NOT NULL,
  first_seen_at timestamptz NOT NULL,
  last_seen_at timestamptz NOT NULL,
  CONSTRAINT uq_known_devices_organization_id_user_id_device_hash
    UNIQUE (organization_id, user_id, device_hash),
  CONSTRAINT fk_known_devices_organization_id_user_id
    FOREIGN KEY (organization_id, user_id) REFERENCES users (organization_id, id)
)
""")
    protect("known_devices", "SELECT, INSERT, UPDATE, DELETE")
