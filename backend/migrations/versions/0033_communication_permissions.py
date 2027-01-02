"""Permissions for communication, given to the standard roles of every customer."""

from alembic import op
from sqlalchemy import text

revision = "0033"
down_revision = "0032"
branch_labels = None
depends_on = None

# Copied, not imported: a migration must not change when the catalogue does.
# code, description, administrative, highest scope, organization scope only
PERMISSIONS = [
    ("message.setup", "Set up messaging and automatic notices", True, "organization", False),
    ("circular.send", "Send circulars to schools, campuses and staff", True, "organization", False),
    ("circular.section", "Send circulars to sections taught", False, "organization", False),
    ("circular.alert", "Send emergency alerts", True, "organization", False),
    ("message.converse", "Write with guardians of own students", False, "organization", False),
    ("message.oversee", "Open a conversation with a reason", True, "organization", False),
]
EVERYTHING = [code for code, *_ in PERMISSIONS]
ROLES = {
    "organization_administrator": [c for c in EVERYTHING if c != "message.converse"],
    "school_administrator": [
        "message.setup",
        "circular.send",
        "circular.section",
        "circular.alert",
    ],
    "principal": [c for c in EVERYTHING if c != "message.setup"],
    "teacher": ["circular.section", "message.converse"],
}


def upgrade() -> None:
    db = op.get_bind()
    db.execute(
        text("INSERT INTO permissions VALUES (:code, :description, :admin, :scope, :only)"),
        [
            {"code": c, "description": d, "admin": a, "scope": s, "only": o}
            for c, d, a, s, o in PERMISSIONS
        ],
    )
    # Forced row security hides every customer from this account too. It is lifted for the table
    # owner only, and ALTER TABLE keeps other connections out until this transaction ends.
    for table in ("roles", "role_permissions"):
        db.execute(text(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY"))
    for key, codes in ROLES.items():
        db.execute(
            text(
                "INSERT INTO role_permissions (organization_id, role_id, permission_code)"
                " SELECT organization_id, id, unnest(CAST(:codes AS text[]))"
                " FROM roles WHERE standard_key = :key"
            ),
            {"codes": codes, "key": key},
        )
    for table in ("roles", "role_permissions"):
        db.execute(text(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY"))
