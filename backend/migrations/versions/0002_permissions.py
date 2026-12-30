"""Permissions and the platform administrator role."""

from alembic import op
from helpers import run
from sqlalchemy import text

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

PLATFORM_ID = "00000000-0000-7000-8000-000000000001"
ROLE_ID = "00000000-0000-7000-8000-000000000002"

# Copied, not imported: a migration must not change when the catalogue does.
# code, description, administrative, highest scope, organization scope only
PERMISSIONS = [
    ("organization.view", "View organization settings", False, "organization", False),
    ("organization.update", "Change organization settings and logo", True, "organization", True),
    ("school.view", "View schools and campuses in scope", False, "organization", False),
    ("school.manage", "Add, edit and deactivate schools", True, "organization", False),
    ("campus.manage", "Add, edit and deactivate campuses", True, "organization", False),
    ("user.view", "View users with a role in scope", False, "organization", False),
    ("user.invite", "Invite or create users", True, "organization", False),
    ("user.manage", "Edit, deactivate and reactivate users", True, "organization", False),
    ("user.reset_access", "Reset passwords and MFA", True, "organization", False),
    ("role.view", "View roles", False, "organization", False),
    ("role.manage", "Create and edit custom roles", True, "organization", True),
    ("role.assign", "Assign and remove roles", True, "organization", False),
    ("audit.view", "Search audit events in scope", True, "organization", False),
    (
        "platform.organizations",
        "Create, view, suspend and reactivate customers",
        True,
        "platform",
        True,
    ),
    ("platform.reset_access", "Reset MFA for a sole administrator", True, "platform", True),
    ("platform.audit", "Search platform audit events", True, "platform", True),
]


def upgrade() -> None:
    db = op.get_bind()
    db.execute(
        text("INSERT INTO permissions VALUES (:code, :description, :admin, :scope, :only)"),
        [
            {"code": c, "description": d, "admin": a, "scope": s, "only": o}
            for c, d, a, s, o in PERMISSIONS
        ],
    )
    run(f"""
SELECT set_config('app.organization_id', '{PLATFORM_ID}', true);
INSERT INTO roles (id, organization_id, name, description, standard_key, status)
VALUES ('{ROLE_ID}', '{PLATFORM_ID}', 'Platform administrator', '',
  'platform_administrator', 'active');
INSERT INTO role_permissions
SELECT '{PLATFORM_ID}', '{ROLE_ID}', code FROM permissions WHERE highest_scope = 'platform'
""")
