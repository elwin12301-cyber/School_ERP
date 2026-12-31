"""Permissions for attendance, given to the standard roles of new and existing customers."""

from alembic import op
from sqlalchemy import text

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None

# Copied, not imported: a migration must not change when the catalogue does.
# code, description, administrative, highest scope, organization scope only
PERMISSIONS = [
    (
        "attendance.view",
        "See attendance of sections a person is class teacher of",
        False,
        "organization",
        False,
    ),
    ("attendance.view_all", "See attendance of every section", False, "organization", False),
    ("attendance.mark", "Mark attendance, record leave and calls", False, "organization", False),
    ("attendance.correct", "Change attendance after the time limit", True, "organization", False),
    ("attendance.settings", "Set school days and attendance rules", True, "organization", False),
    ("attendance.export", "Download attendance", True, "organization", False),
]
EVERYTHING = [code for code, *_ in PERMISSIONS]
ROLES = {
    "organization_administrator": EVERYTHING,
    "school_administrator": EVERYTHING,
    "principal": [code for code in EVERYTHING if code != "attendance.settings"],
    "teacher": ["attendance.view", "attendance.mark"],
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
