"""Permissions for the library, given to the standard roles of every customer."""

from alembic import op
from sqlalchemy import text

revision = "0037"
down_revision = "0036"
branch_labels = None
depends_on = None

# Copied, not imported: a migration must not change when the catalogue does.
# code, description, administrative, highest scope, organization scope only
PERMISSIONS = [
    ("library.view", "See the catalogue and library reports", False, "organization", False),
    ("library.lend", "Lend and return books and see borrowers", False, "organization", False),
    (
        "library.manage",
        "Manage the catalogue, stock checks and digital items",
        True,
        "organization",
        False,
    ),
    (
        "library.approve",
        "Approve waived staff fines and written-off books",
        True,
        "organization",
        False,
    ),
]
EVERYTHING = [code for code, *_ in PERMISSIONS]
ROLES = {
    "organization_administrator": EVERYTHING,
    "school_administrator": EVERYTHING,
    "librarian": ["library.view", "library.lend", "library.manage"],
    "principal": ["library.view", "library.approve"],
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
