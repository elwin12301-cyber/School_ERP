"""The database protects staff and salary records, whatever the application does (FR-017)."""

import pytest
from sqlalchemy import text

from erp.core.tenancy import tenant_transaction
from erp.modules.hr.models import ADD_ONLY, TABLES
from tests.isolation.test_academic_tables import refuses
from tests.isolation.test_student_tables import copy


@pytest.fixture
def case(world):
    org = world.org()
    return org, org.hr(org.student(org.academics()))


def sql(statement, **values):
    return lambda db: db.execute(text(statement), values)


@pytest.mark.parametrize("table", [*ADD_ONLY, "attendance_months"])
def test_what_was_recorded_cannot_be_rewritten(case, table):
    org, _ = case
    for statement in (
        f"DELETE FROM {table}",
        f"TRUNCATE {table}",
        f"UPDATE {table} SET organization_id = organization_id",
    ):
        refuses(org, "permission denied", sql(statement))


@pytest.mark.parametrize("table", ["staff", "payroll_months", "advances", "staff_days"])
def test_records_are_not_deleted(case, table):
    refuses(case[0], "permission denied", sql(f"DELETE FROM {table}"))


def test_an_approved_month_and_its_slips_are_fixed(case):
    org, c = case
    with tenant_transaction(org.id) as db:
        db.execute(
            text("UPDATE payroll_months SET status = 'approved', approved_by = :u WHERE id = :i"),
            {"u": org.person("principal", 0).id, "i": c.ids["month_id"]},
        )
    for statement in ("UPDATE slips SET net = 0", "DELETE FROM slips"):
        refuses(org, "an approved month cannot change", sql(statement))
    refuses(
        org, "an approved month cannot change", sql("UPDATE payroll_months SET status = 'draft'")
    )


def test_other_organizations_cannot_be_linked_or_seen(world, case):
    org, c = case
    other = world.org()
    foreign = other.hr(other.student(other.academics()))
    wrong = {"staff_id": foreign.ids["staff_id"], "number": "EMP-L9999"}
    letter = c.ids["letter_id"]
    refuses(org, "fk_letters_staff", lambda db: copy(db, "letters", letter, **wrong))
    empty = world.org()
    with tenant_transaction(empty.id) as db:
        for table in TABLES:
            assert db.scalar(text(f"SELECT count(*) FROM {table}")) == 0, table
