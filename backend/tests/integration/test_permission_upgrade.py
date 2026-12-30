"""Existing customers receive the new permissions (FR-024, research R6)."""

import importlib.util
import re
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, text

from erp.core.settings import get_settings
from erp.modules.access.catalogue import STANDARD_ROLES

ROOT = Path(__file__).parents[2]
NEW = {
    "academic.view",
    "academic.manage",
    "academic.reopen",
    "section.manage",
    "teaching.view",
    "teaching.assign",
}


@pytest.fixture
def migration(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "migrations"))
    path = ROOT / "migrations" / "versions" / "0008_academic_permissions.py"
    spec = importlib.util.spec_from_file_location("m0008", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def codes(db, organization_id):
    db.execute(
        text("SELECT set_config('app.organization_id', :o, true)"), {"o": str(organization_id)}
    )
    rows = db.execute(
        text(
            "SELECT r.name, r.standard_key, array_agg(p.permission_code::text)"
            " FROM roles r JOIN role_permissions p ON p.role_id = r.id GROUP BY 1, 2"
        )
    )
    return {key or name: set(granted) for name, key, granted in rows}


def test_standard_roles_grow_and_custom_roles_do_not(world, migration):
    org, other = world.org(), world.org()
    org.custom_role("school.view", "role.assign")
    engine = create_engine(get_settings().database_url("owner"))
    with engine.connect() as db:
        # Go back to the state before the migration. Everything here is rolled back.
        for table in ("roles", "role_permissions"):
            db.execute(text(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY"))
        for table, column in (("role_permissions", "permission_code"), ("permissions", "code")):
            db.execute(text(f"DELETE FROM {table} WHERE {column} = ANY(:c)"), {"c": list(NEW)})
        for table in ("roles", "role_permissions"):
            db.execute(text(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY"))
        before = codes(db, org.id)
        assert not any(NEW & granted for granted in before.values())

        with Operations.context(MigrationContext.configure(db)):
            migration.upgrade()

        for customer in (org, other):
            after = codes(db, customer.id)
            for key, (_, wanted) in STANDARD_ROLES.items():
                assert after[key] == set(wanted), key
        after = codes(db, org.id)
        custom = [name for name in before if name not in STANDARD_ROLES]
        assert custom and all(after[name] == before[name] for name in custom)
        forced = db.execute(
            text(
                "SELECT bool_and(relforcerowsecurity) FROM pg_class"
                " WHERE relname IN ('roles', 'role_permissions')"
            )
        ).scalar()
        assert forced
        db.rollback()
    engine.dispose()


def test_the_catalogue_matches_the_contract():
    path = Path(get_specs()) / "002-academic-setup" / "contracts" / "permissions.md"
    documented = set(re.findall(r"^\| `([a-z]+\.[a-z_]+)`", path.read_text("utf-8"), re.M))
    assert documented == NEW
    held = {key: NEW & set(granted) for key, (_, granted) in STANDARD_ROLES.items()}
    assert held.pop("organization_administrator") == NEW
    assert held.pop("school_administrator") == NEW - {"academic.reopen"}
    assert held.pop("principal") == {"academic.view", "teaching.view", "teaching.assign"}
    assert all(granted == {"academic.view"} for granted in held.values())


def get_specs() -> str:
    import os

    return os.environ.get("ERP_SPECS", str(ROOT.parent / "specs"))


def test_a_refused_role_names_what_is_missing(world):
    org = world.org()
    role = org.custom_role("school.view", "role.assign", "user.view", "user.invite")
    actor, teacher = org.person(role, 0), org.person("other_staff", 0)
    body = org.scope_json(org.role("teacher"), 0)
    answer = actor.browser.post(f"/users/{teacher.id}/assignments", json=body)
    assert answer.status_code == 403
    assert answer.json()["fields"] == {"missing_permissions": "academic.view"}
