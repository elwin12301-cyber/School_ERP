"""Permissions for fees, given to the standard roles of new and existing customers."""

from alembic import op
from sqlalchemy import text

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None

# Copied, not imported: a migration must not change when the catalogue does.
# code, description, administrative, highest scope, organization scope only
PERMISSIONS = [
    ("fee.view", "See fees, receipts and reports", False, "organization", False),
    ("fee.settings", "Set up fees and rules", True, "organization", False),
    ("fee.charge", "Charge students", True, "organization", False),
    ("fee.collect", "Collect fees and give receipts", True, "organization", False),
    ("fee.request", "Ask for concessions, cancellations and refunds", False, "organization", False),
    ("fee.approve", "Approve concessions, cancellations and refunds", True, "organization", False),
    ("fee.export", "Download fee lists and reports", True, "organization", False),
]
EVERYTHING = [code for code, *_ in PERMISSIONS]
ROLES = {
    "organization_administrator": EVERYTHING,
    "school_administrator": EVERYTHING,
    "principal": ["fee.view", "fee.request", "fee.approve", "fee.export"],
    "accountant": ["fee.view", "fee.charge", "fee.collect", "fee.request", "fee.export"],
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
