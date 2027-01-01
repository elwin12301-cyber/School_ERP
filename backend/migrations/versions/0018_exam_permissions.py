"""Permissions for exams, given to the standard roles of new and existing customers."""

from alembic import op
from sqlalchemy import text

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None

# Copied, not imported: a migration must not change when the catalogue does.
# code, description, administrative, highest scope, organization scope only
PERMISSIONS = [
    ("exam.view", "See exams, plans and the exam timetable", False, "organization", False),
    ("exam.settings", "Set up exams, plans and grading", True, "organization", False),
    ("exam.schedule", "Plan the exam timetable", False, "organization", False),
    ("mark.enter", "Enter marks of own subjects", False, "organization", False),
    ("mark.enter_all", "Enter marks of every subject", True, "organization", False),
    ("result.view", "See results of own subjects and section", False, "organization", False),
    ("result.view_all", "See marks and results of every section", False, "organization", False),
    ("result.publish", "Check and publish results", True, "organization", False),
    ("result.correct", "Ask for corrections of results", False, "organization", False),
    ("result.approve", "Approve corrections of results", True, "organization", False),
    ("result.export", "Download result sheets", True, "organization", False),
]
EVERYTHING = [code for code, *_ in PERMISSIONS]
ROLES = {
    "organization_administrator": EVERYTHING,
    "school_administrator": [
        c for c in EVERYTHING if c not in ("result.publish", "result.approve")
    ],
    "principal": [
        "exam.view",
        "exam.schedule",
        *(c for c in EVERYTHING if c.startswith("result.")),
    ],
    "teacher": ["exam.view", "mark.enter", "result.view", "result.correct"],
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
