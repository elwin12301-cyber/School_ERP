"""The database protects applicants, whatever the application does (FR-024, FR-037)."""

import pytest
from sqlalchemy import text

from erp.core.tenancy import tenant_transaction
from erp.modules.admissions.models import ADD_ONLY, TABLES
from tests.isolation.test_academic_tables import refuses
from tests.isolation.test_student_tables import copy


@pytest.fixture
def case(world):
    org = world.org()
    return org, org.admissions(org.student(org.academics()))


def sql(statement, **values):
    return lambda db: db.execute(text(statement), values)


@pytest.mark.parametrize("table", ADD_ONLY)
def test_what_was_recorded_cannot_be_rewritten(case, table):
    org, _ = case
    for statement in (
        f"DELETE FROM {table}",
        f"TRUNCATE {table}",
        f"UPDATE {table} SET organization_id = organization_id",
    ):
        refuses(org, "permission denied", sql(statement))


@pytest.mark.parametrize("table", ["admission_settings", "applications", "enquiries"])
def test_records_are_not_deleted(case, table):
    refuses(case[0], "permission denied", sql(f"DELETE FROM {table}"))


def test_a_young_class_has_no_test_or_interview(case):
    """Not even by writing to the database directly."""
    org, c = case
    change = sql(
        "UPDATE round_classes SET steps_on = true WHERE id = :i", i=c.ids["young_class_id"]
    )
    refuses(org, "ck_round_classes_no_screening", change)
    step = c.ids["step_id"]
    moved = {"round_class_id": c.ids["young_class_id"]}
    refuses(org, "fk_steps_class", lambda db: copy(db, "selection_steps", step, **moved))
    claimed = {**moved, "young": True}
    refuses(
        org, "ck_selection_steps_no_screening",
        lambda db: copy(db, "selection_steps", step, **claimed),
    )  # fmt: skip
    # A class with a step cannot be turned into a young class either.
    refuses(
        org, "fk_steps_class",
        sql("UPDATE round_classes SET young = true, steps_on = false WHERE id = :i",
            i=c.ids["senior_class_id"]),
    )  # fmt: skip


def test_rows_of_other_schools_cannot_be_linked(case):
    org, c = case
    other = org.admissions(org.student(org.academics(1)))
    mine = c.ids["application_id"]
    for column, value, rule in (
        ("round_class_id", other.ids["senior_class_id"], "fk_applications_class"),
        ("campus_id", other.setup.campus_id, "fk_applications_campus"),
    ):
        change = sql(f"UPDATE applications SET {column} = :v WHERE id = :i", v=value, i=mine)
        refuses(org, rule, change)
    change = sql(
        "UPDATE round_classes SET round_id = :v WHERE id = :i",
        v=other.ids["round_id"], i=c.ids["young_class_id"],
    )  # fmt: skip
    refuses(org, "fk_rc_round", change)


def test_other_organizations_cannot_be_linked_or_seen(world, case):
    org, c = case
    other = world.org()
    foreign = other.admissions(other.student(other.academics()))
    wrong = {"application_id": foreign.ids["application_id"]}
    row = c.ids["applicant_guardian_id"]
    refuses(org, "fk_ag_application", lambda db: copy(db, "applicant_guardians", row, **wrong))
    empty = world.org()
    with tenant_transaction(empty.id) as db:
        for table in TABLES:
            assert db.scalar(text(f"SELECT count(*) FROM {table}")) == 0, table


def test_states_agree_with_the_rest_of_the_row(case):
    org, _ = case
    change = "UPDATE applications SET {}"
    refuses(org, "ck_applications_admitted", sql(change.format("status = 'admitted'")))
    refuses(org, "ck_applications_wait", sql(change.format("status = 'waiting_list'")))
    refuses(org, "ck_applications_details", sql(change.format("full_name = NULL")))
    refuses(org, "ck_enquiries_closed", sql("UPDATE enquiries SET status = 'closed'"))
