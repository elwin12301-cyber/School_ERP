"""Permissions for staff and payroll, given to the standard roles of every customer."""

from alembic import op
from sqlalchemy import text

revision = "0030"
down_revision = "0029"
branch_labels = None
depends_on = None

# Copied, not imported: a migration must not change when the catalogue does.
# code, description, administrative, highest scope, organization scope only
PERMISSIONS = [
    ("hr.view", "See staff records, who is away and reports", False, "organization", False),
    ("hr.setup", "Set up staff leave and weekly days off", True, "organization", False),
    ("hr.manage", "Keep staff records, leaving and letters", True, "organization", False),
    ("hr.document", "Add and open staff documents", True, "organization", False),
    ("hr.attendance", "Record attendance of staff", False, "organization", False),
    ("hr.leave", "Approve leave of staff", False, "organization", False),
    ("hr.export", "Download staff lists", True, "organization", False),
    ("payroll.prepare", "Set salaries and prepare a month", True, "organization", False),
    ("payroll.approve", "See and approve salaries", True, "organization", False),
]
EVERYTHING = [code for code, *_ in PERMISSIONS]
ROLES = {
    "organization_administrator": EVERYTHING,
    "school_administrator": [c for c in EVERYTHING if c.startswith("hr.")],
    "principal": ["hr.view", "hr.attendance", "hr.leave", "payroll.approve"],
    "accountant": ["payroll.prepare"],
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
