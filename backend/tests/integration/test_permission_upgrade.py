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
STUDENTS = {
    "student.view",
    "student.view_all",
    "student.view_personal",
    "student.view_contacts",
    "student.view_restricted",
    "student.manage",
    "student.enrol",
    "student.import",
    "student.export",
    "student.settings",
}
ATTENDANCE = {
    f"attendance.{name}" for name in ("view", "view_all", "mark", "correct", "settings", "export")
}
FEES = {
    f"fee.{name}"
    for name in ("view", "settings", "charge", "collect", "request", "approve", "export")
}
EXAMS = {
    *(f"exam.{name}" for name in ("view", "settings", "schedule")),
    *("mark.enter", "mark.enter_all"),
    *(f"result.{x}" for x in ("view", "view_all", "publish", "correct", "approve", "export")),
}
PORTAL = {"portal.view", "portal.manage", "payment.view", "payment.settings"}
NEW = {
    "academic.view",
    "academic.manage",
    "academic.reopen",
    "section.manage",
    "teaching.view",
    "teaching.assign",
}


@pytest.fixture
def migrations(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "migrations"))
    modules = []
    for name in (
        "0008_academic_permissions",
        "0010_student_permissions",
        "0013_attendance_permissions",
        "0015_fee_permissions",
        "0018_exam_permissions",
        "0021_portal_permissions",
    ):
        path = ROOT / "migrations" / "versions" / f"{name}.py"
        spec = importlib.util.spec_from_file_location(name, path)
        modules.append(importlib.util.module_from_spec(spec))
        spec.loader.exec_module(modules[-1])
    return modules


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


def test_standard_roles_grow_and_custom_roles_do_not(world, migrations):
    org, other = world.org(), world.org()
    org.custom_role("school.view", "role.assign")
    engine = create_engine(get_settings().database_url("owner"))
    with engine.connect() as db:
        # Go back to the state before the migration. Everything here is rolled back.
        for table in ("roles", "role_permissions"):
            db.execute(text(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY"))
        for table, column in (("role_permissions", "permission_code"), ("permissions", "code")):
            db.execute(
                text(f"DELETE FROM {table} WHERE {column} = ANY(:c)"),
                {"c": list(NEW | STUDENTS | ATTENDANCE | FEES | EXAMS | PORTAL)},
            )
        for table in ("roles", "role_permissions"):
            db.execute(text(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY"))
        before = codes(db, org.id)
        assert not any(
            (NEW | STUDENTS | ATTENDANCE | FEES | EXAMS | PORTAL) & granted
            for granted in before.values()
        )

        with Operations.context(MigrationContext.configure(db)):
            for migration in migrations:
                migration.upgrade()
        administrative = set(
            db.execute(text("SELECT code FROM permissions WHERE is_admin")).scalars()
        )
        assert "teaching.assign" in administrative
        assert administrative & STUDENTS == STUDENTS - {
            "student.view",
            "student.view_all",
            "student.view_personal",
            "student.view_contacts",
        }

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


def test_the_student_permissions_match_the_contract():
    path = Path(get_specs()) / "003-student-records" / "contracts" / "permissions.md"
    documented = set(re.findall(r"^\| `([a-z]+\.[a-z_]+)`", path.read_text("utf-8"), re.M))
    assert documented == STUDENTS
    held = {key: STUDENTS & set(granted) for key, (_, granted) in STANDARD_ROLES.items()}
    assert held.pop("organization_administrator") == STUDENTS
    assert held.pop("school_administrator") == STUDENTS
    sees = {"student.view", "student.view_all", "student.view_contacts"}
    assert held.pop("accountant") == sees
    assert held.pop("principal") == sees | {"student.view_personal", "student.view_restricted"}
    assert held.pop("teacher") == {"student.view"}
    assert not any(held.values())


def test_the_attendance_permissions_match_the_contract():
    path = Path(get_specs()) / "004-student-attendance" / "contracts" / "permissions.md"
    documented = set(re.findall(r"^\| `([a-z]+\.[a-z_]+)`", path.read_text("utf-8"), re.M))
    assert documented == ATTENDANCE
    held = {key: ATTENDANCE & set(granted) for key, (_, granted) in STANDARD_ROLES.items()}
    assert held.pop("organization_administrator") == ATTENDANCE
    assert held.pop("school_administrator") == ATTENDANCE
    assert held.pop("principal") == ATTENDANCE - {"attendance.settings"}
    assert held.pop("teacher") == {"attendance.view", "attendance.mark"}
    assert not any(held.values())


def test_the_fee_permissions_match_the_contract():
    path = Path(get_specs()) / "005-fees" / "contracts" / "permissions.md"
    documented = set(re.findall(r"^\| `([a-z]+\.[a-z_]+)`", path.read_text("utf-8"), re.M))
    assert documented == FEES
    held = {key: FEES & set(granted) for key, (_, granted) in STANDARD_ROLES.items()}
    assert held.pop("organization_administrator") == held.pop("school_administrator") == FEES
    sees = {"fee.view", "fee.request", "fee.export"}
    assert held.pop("principal") == sees | {"fee.approve"}
    assert held.pop("accountant") == sees | {"fee.charge", "fee.collect"}
    assert not any(held.values())


def test_the_exam_permissions_match_the_contract():
    path = Path(get_specs()) / "006-exams-report-cards" / "contracts" / "permissions.md"
    documented = set(re.findall(r"^\| `([a-z]+\.[a-z_]+)`", path.read_text("utf-8"), re.M))
    assert documented == EXAMS
    held = {key: EXAMS & set(granted) for key, (_, granted) in STANDARD_ROLES.items()}
    assert held.pop("organization_administrator") == EXAMS
    assert held.pop("school_administrator") == EXAMS - {"result.publish", "result.approve"}
    results = {x for x in EXAMS if x.startswith("result.")}
    assert held.pop("principal") == results | {"exam.view", "exam.schedule"}
    assert held.pop("teacher") == {"exam.view", "mark.enter", "result.view", "result.correct"}
    assert not any(held.values())


def test_the_portal_permissions_match_the_contract():
    path = Path(get_specs()) / "007-parent-portal" / "contracts" / "permissions.md"
    documented = set(re.findall(r"^\| `([a-z]+\.[a-z_]+)`", path.read_text("utf-8"), re.M))
    assert documented >= PORTAL
    held = {key: PORTAL & set(granted) for key, (_, granted) in STANDARD_ROLES.items()}
    assert held.pop("organization_administrator") == PORTAL
    assert held.pop("school_administrator") == PORTAL - {"payment.settings"}
    assert held.pop("principal") == {"portal.view", "payment.view"}
    assert held.pop("accountant") == {"payment.view"}
    assert held.pop("teacher") == {"portal.view"}
    assert not any(held.values())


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
    assert answer.json()["fields"] == {
        "missing_permissions": "academic.view, attendance.mark, attendance.view, "
        "circular.section, exam.view, mark.enter, message.converse, portal.view, "
        "result.correct, result.view, student.view, trip.mark"
    }
