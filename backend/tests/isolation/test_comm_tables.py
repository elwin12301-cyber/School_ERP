"""The database protects circulars and conversations, whatever the application does (FR-023)."""

import pytest
from sqlalchemy import text

from erp.core.tenancy import tenant_transaction
from erp.modules.communication.models import TABLES
from tests.isolation.test_academic_tables import refuses


@pytest.fixture
def case(world):
    org = world.org()
    return org, org.comm(org.student(org.academics()))


def sql(statement):
    return lambda db: db.execute(text(statement))


@pytest.mark.parametrize("table", ["comm_thread_messages", "comm_thread_openings"])
def test_what_was_said_cannot_be_rewritten(case, table):
    column = "body" if table == "comm_thread_messages" else "reason"
    for statement in (f"DELETE FROM {table}", f"UPDATE {table} SET {column} = 'other'"):
        refuses(case[0], "permission denied", sql(statement))


@pytest.mark.parametrize("table", ["circulars", "comm_recipients", "comm_deliveries"])
def test_records_are_not_deleted(case, table):
    refuses(case[0], "permission denied", sql(f"DELETE FROM {table}"))


def test_other_organizations_see_nothing(world, case):
    empty = world.org()
    with tenant_transaction(empty.id) as db:
        for table in TABLES:
            assert db.scalar(text(f"SELECT count(*) FROM {table}")) == 0, table
