"""Permissions for academic setup, given to the standard roles of new and existing customers."""

from alembic import op
from sqlalchemy import text

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

# Copied, not imported: a migration must not change when the catalogue does.
# code, description, administrative, highest scope, organization scope only
PERMISSIONS = [
    ("academic.view", "View years, classes, sections and subjects", False, "organization", False),
    ("academic.manage", "Change years, classes and subjects", True, "organization", False),
    ("academic.reopen", "Reopen a closed academic year", True, "organization", True),
    ("section.manage", "Add, edit and deactivate sections", True, "organization", False),
    ("teaching.view", "View all teacher assignments in scope", False, "organization", False),
    ("teaching.assign", "Assign teachers to sections", False, "organization", False),
]
MANAGE = ["academic.view", "academic.manage", "section.manage", "teaching.view", "teaching.assign"]
ROLES = {
    "organization_administrator": [*MANAGE, "academic.reopen"],
    "school_administrator": MANAGE,
    "principal": ["academic.view", "teaching.view", "teaching.assign"],
    "teacher": ["academic.view"],
    "accountant": ["academic.view"],
    "transport_staff": ["academic.view"],
    "librarian": ["academic.view"],
    "other_staff": ["academic.view"],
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
