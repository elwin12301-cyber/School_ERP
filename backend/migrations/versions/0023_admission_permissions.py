"""Permissions for admissions, given to the standard roles of every customer."""

from alembic import op
from sqlalchemy import text

revision = "0023"
down_revision = "0022"
branch_labels = None
depends_on = None

# Copied, not imported: a migration must not change when the catalogue does.
# code, description, administrative, highest scope, organization scope only
PERMISSIONS = [
    (
        "admission.view",
        "See admission rounds, enquiries and applications",
        False,
        "organization",
        False,
    ),
    ("admission.setup", "Set up admission rounds and classes", True, "organization", False),
    ("admission.handle", "Record enquiries and check applications", False, "organization", False),
    ("admission.result", "Record results of tests and interviews", False, "organization", False),
    ("admission.decide", "Offer places and keep the waiting list", True, "organization", False),
    ("admission.admit", "Admit applicants as students", False, "organization", False),
    ("admission.fee", "Take fees of applicants", False, "organization", False),
    ("admission.export", "Download admission lists", True, "organization", False),
]
EVERYTHING = [code for code, *_ in PERMISSIONS]
ROLES = {
    "organization_administrator": EVERYTHING,
    "school_administrator": [
        c for c in EVERYTHING if c not in ("admission.decide", "admission.fee")
    ],
    "principal": ["admission.view", "admission.result", "admission.decide"],
    "accountant": ["admission.fee"],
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
