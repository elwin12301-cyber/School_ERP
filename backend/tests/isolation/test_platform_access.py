"""Platform administrators cannot read school data (FR-010)."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from erp.core.tenancy import tenant_transaction
from tests.isolation.test_all_operations import all_operations


def test_platform_administrators_get_no_customer_operation(app, world):
    org = world.org()
    admin = world.platform_admin().browser
    # The provider proves itself with a signature, not with a session: test_online_payments.
    own = {"public", "partial", "session", "provider", "applicant"}
    spec = app.openapi()["paths"]
    rules = {op["operationId"]: op["x-permission"] for i in spec.values() for op in i.values()}
    checked = 0
    for operation, method, path in all_operations(app):
        if rules[operation] in own or rules[operation].startswith("platform."):
            continue
        filled = path.replace("{", "").replace("}", "")
        for name in ("user_id", "school_id", "campus_id", "role_id", "assignment_id"):
            filled = filled.replace(name, str(org.id))
        assert admin.request(method, filled).status_code == 403, operation
        checked += 1
    assert checked > 20


def test_visible_details_are_limited(world):
    org = world.org()
    org.person("teacher", 0, name="Private Teacher")
    org.person("organization_administrator", name="Contact Person")
    admin = world.platform_admin().browser
    answer = admin.get(f"/platform/organizations/{org.id}")
    assert "Contact Person" in answer.text and "Private Teacher" not in answer.text
    assert set(answer.json()["administrators"][0]) == {"id", "full_name", "email", "status"}
    org.browser().post("/auth/sign-in", json={"identifier": "nobody", "password": "x"})
    history = admin.get("/platform/audit-events", params={"limit": 100}).text
    assert "nobody" not in history and "Private Teacher" not in history


@pytest.mark.parametrize(
    "statement",
    [
        "SELECT hash FROM password_credentials",
        "SELECT encrypted_secret FROM totp_credentials",
        "SELECT code_hash FROM recovery_codes",
        "SELECT token_hash FROM sessions",
        "SELECT * FROM user_tokens",
        "SELECT * FROM google_links",
        "SELECT * FROM sign_in_attempts",
        "UPDATE users SET status = 'active'",
        "DELETE FROM role_assignments",
    ],
)
def test_the_platform_role_cannot_reach_credentials(world, statement):
    org = world.org()
    with (
        pytest.raises(DBAPIError, match="permission denied"),
        tenant_transaction(org.id, "platform") as db,
    ):
        db.execute(text(statement))
