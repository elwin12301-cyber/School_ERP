"""The database protects access and payments, whatever the application does (FR-005, FR-019)."""

import pytest
from sqlalchemy import text

from erp.modules.portal.models import ADD_ONLY
from tests.isolation.test_academic_tables import refuses
from tests.isolation.test_student_tables import copy


@pytest.fixture
def child(world):
    org = world.org()
    return org, org.portal(org.exams(org.fees(org.student(org.academics()))))


def sql(statement, **values):
    return lambda db: db.execute(text(statement), values)


@pytest.mark.parametrize("table", [*ADD_ONLY, "online_payments"])
def test_what_was_recorded_cannot_be_rewritten(child, table):
    org, _ = child
    for statement in (
        f"DELETE FROM {table}",
        f"TRUNCATE {table}",
        f"UPDATE {table} SET organization_id = organization_id",
    ):
        refuses(org, "permission denied", sql(statement))


@pytest.mark.parametrize("table", ["portal_access", "payment_attempts", "online_refunds"])
def test_nothing_is_deleted(child, table):
    refuses(child[0], "permission denied", sql(f"DELETE FROM {table}"))


def test_a_guardian_cannot_receive_a_role(child):
    """Not even by writing to the database directly."""
    org, c = child
    give = (
        "INSERT INTO role_assignments (id, organization_id, user_id, role_id, scope_type{column})"
        " VALUES (gen_random_uuid(), :o, :u, :r, 'organization'{value})"
    )
    values = {"o": org.id, "u": c.ids["user_id"], "r": org.role("teacher")}
    usual = give.format(column="", value="")
    refuses(org, "fk_role_assignments_user", sql(usual, **values))
    claimed = give.format(column=", user_kind", value=", 'guardian'")
    refuses(org, "ck_role_assignments_user_kind", sql(claimed, **values))


def test_an_account_never_changes_its_kind(child):
    org, c = child
    for kind, person in (("staff", c.ids["user_id"]), ("guardian", c.setup.teacher.id)):
        change = sql("UPDATE users SET kind = :k WHERE id = :u", k=kind, u=person)
        refuses(org, "this value never changes", change)


def test_staff_accounts_cannot_open_the_portal(child):
    org, c = child
    change = sql("UPDATE portal_access SET user_id = :u", u=c.setup.teacher.id)
    refuses(org, "fk_portal_access_user", change)


def test_one_account_for_each_guardian(world, child):
    org, c = child
    other = org.student(c.setup, "Other Child")
    family = org.guardian(other)
    change = "UPDATE portal_access SET {} WHERE user_id = :u"
    same_account = sql(change.format("user_id = :v"), u=family.id, v=c.ids["user_id"])
    refuses(org, "ex_portal_access_guardian", same_account)
    values = {"u": family.id, "v": c.guardian}
    refuses(org, "ex_portal_access_account", sql(change.format("guardian_id = :v"), **values))


def test_a_payment_is_entered_once(child):
    org, c = child
    row = c.ids["online_payment_id"]
    refuses(org, "uq_online_payments_provider", lambda db: copy(db, "online_payments", row))
    again = {"provider_payment_id": "pay_other"}
    refuses(org, "uq_online_payments_entry", lambda db: copy(db, "online_payments", row, **again))


def test_a_confirmed_attempt_never_changes(child):
    org, _ = child
    for change in ("status = 'failed'", "amount = 1", "order_id = 'x'"):
        refuses(org, "this value never changes", sql(f"UPDATE payment_attempts SET {change}"))


def test_only_a_provider_enters_money_without_a_person(child):
    org, c = child
    entry, person = c.ids["online_entry_id"], c.setup.teacher.id
    for rule, values in (
        ("ck_fee_entries_recorded_by", {"from_provider": False}),
        ("ck_fee_entries_recorded_by", {"recorded_by": person}),
        ("ck_fee_entries_money", {"collector_id": person}),
        ("ck_fee_entries_from_provider", {"method": "cash"}),
    ):
        refuses(org, rule, lambda db, v=values: copy(db, "fee_entries", entry, **v))
    unpaid = {"recorded_by": None, "from_provider": True, "attempt": 9}
    refuses(
        org, "ck_fee_entries_from_provider", lambda db: copy(db, "fee_entries", c.charge, **unpaid)
    )


def test_rows_of_other_schools_and_students_cannot_be_linked(child):
    org, c = child
    other = org.portal(org.exams(org.fees(org.student(org.academics(1)))))
    wrong = {"provider_payment_id": "pay_x", "entry_id": other.ids["charge_id"]}
    row = c.ids["online_payment_id"]
    refuses(org, "fk_online_payments_entry", lambda db: copy(db, "online_payments", row, **wrong))
    change = sql("UPDATE settlements SET account_id = :a WHERE id = :s",
                 a=other.ids["account_id"], s=c.ids["settlement_id"])  # fmt: skip
    refuses(org, "fk_settlements_account", change)
    change = sql("UPDATE leave_requests SET campus_id = :c WHERE id = :r",
                 c=other.setup.campus_id, r=c.ids["leave_request_id"])  # fmt: skip
    refuses(org, "fk_leave_requests_campus", change)


def test_a_school_has_one_account_in_use(child):
    org, c = child
    row = c.ids["account_id"]
    refuses(org, "uq_payment_accounts_current", lambda db: copy(db, "payment_accounts", row))


def test_decisions_need_a_person_and_a_reason(child):
    org, c = child
    change = "UPDATE leave_requests SET status = 'refused'{}"
    nobody = sql(change.format(", answer = 'No'"))
    refuses(org, "ck_leave_requests_decided", nobody)
    by = sql(change.format(", decided_by = :u"), u=c.setup.teacher.id)
    refuses(org, "ck_leave_requests_answer", by)
    refuses(org, "ck_payment_problems_done", sql("UPDATE payment_problems SET status = 'done'"))


def test_other_organizations_see_nothing(world, child):
    from erp.core.tenancy import tenant_transaction
    from erp.modules.payments.models import TABLES as PAYMENTS
    from erp.modules.portal.models import TABLES as PORTAL

    other = world.org()
    with tenant_transaction(other.id) as db:
        for table in (*PORTAL, *PAYMENTS, "leave_requests", "result_releases"):
            assert db.scalar(text(f"SELECT count(*) FROM {table}")) == 0, table
