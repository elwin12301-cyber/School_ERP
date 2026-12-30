"""Operator commands for platform administrators."""

import pytest

from erp import cli
from tests.factories import NEW_PASSWORD, code

BY = ["--operator", "Test Operator", "--reason", "Automated test"]


def test_create_reset_and_deactivate(world, capsys):
    name = world.slug()
    cli.main(["create-platform-admin", "--username", name, "--name", "New Admin", *BY])
    password = capsys.readouterr().out.strip().splitlines()[-1]
    browser = world.browser("admin")
    body = {"identifier": name, "password": password}
    steps = browser.post("/auth/sign-in", json=body).json()["required_steps"]
    assert steps == ["change_password", "enrol_mfa"]
    browser.put("/me/password", json={"new_password": NEW_PASSWORD})
    secret = browser.post("/me/mfa/enrol").json()["secret"]
    assert browser.post("/me/mfa/confirm", json={"code": code(secret)}).status_code == 200
    assert browser.get("/platform/organizations").status_code == 200

    cli.main(["reset-platform-admin-mfa", "--username", name, *BY])
    assert browser.get("/me").status_code == 401
    body["password"] = NEW_PASSWORD
    steps = browser.post("/auth/sign-in", json=body).json()["required_steps"]
    assert steps == ["enrol_mfa"]

    world.platform_admin()  # someone must remain
    cli.main(["deactivate-platform-admin", "--username", name, *BY])
    assert browser.post("/auth/sign-in", json=body).status_code == 401
    mine = [e for e in world.platform().events() if e.actor_label == "Operator: Test Operator"]
    assert {"user.created", "mfa.admin_reset", "user.deactivated"} <= {e.action for e in mine}
    with pytest.raises(SystemExit, match="not_found"):
        cli.main(["deactivate-platform-admin", "--username", "nobody", *BY])


def test_the_last_platform_administrator_stays(world):
    from sqlalchemy import text

    from erp.core.tenancy import tenant_transaction
    from erp.modules.organizations.public import PLATFORM_ID

    keep = world.platform_admin()
    with tenant_transaction(PLATFORM_ID) as db:
        db.execute(text("UPDATE users SET status='inactive' WHERE id <> :i"), {"i": keep.id})
    with pytest.raises(SystemExit, match="last_administrator"):
        cli.main(["deactivate-platform-admin", "--username", keep.username, *BY])
