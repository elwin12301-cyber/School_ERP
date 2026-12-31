"""Permissions for student records, given to the standard roles of new and existing customers.

An assignment now decides which children a teacher sees, so assigning teachers needs MFA too (R7).
"""

from alembic import op
from sqlalchemy import text

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

# Copied, not imported: a migration must not change when the catalogue does.
# code, description, administrative, highest scope, organization scope only
PERMISSIONS = [
    ("student.view", "Open records of the students a person teaches", False, "organization", False),
    (
        "student.view_all",
        "See every student: name, photograph, class and numbers",
        False,
        "organization",
        False,
    ),
    (
        "student.view_personal",
        "See birthdays, personal details and consents",
        False,
        "organization",
        False,
    ),
    ("student.view_contacts", "See guardians and addresses", False, "organization", False),
    (
        "student.view_restricted",
        "See restricted details and documents",
        True,
        "organization",
        False,
    ),
    ("student.manage", "Add and change students and guardians", True, "organization", False),
    (
        "student.enrol",
        "Give places, promote, transfer and record leaving",
        True,
        "organization",
        False,
    ),
    ("student.import", "Load students from a file", True, "organization", False),
    ("student.export", "Download lists of students", True, "organization", False),
    ("student.settings", "Change student settings and houses", True, "organization", False),
]
VIEW = ["student.view", "student.view_all", "student.view_contacts"]
EVERYTHING = [code for code, *_ in PERMISSIONS]
ROLES = {
    "organization_administrator": EVERYTHING,
    "school_administrator": EVERYTHING,
    "principal": [*VIEW, "student.view_personal", "student.view_restricted"],
    "teacher": ["student.view"],
    "accountant": VIEW,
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
    db.execute(text("UPDATE permissions SET is_admin = true WHERE code = 'teaching.assign'"))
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
