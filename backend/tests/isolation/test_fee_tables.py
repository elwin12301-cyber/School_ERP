"""The database protects accounts, whatever the application does (FR-009, FR-013, FR-015)."""

import pytest
from sqlalchemy import text

from erp.modules.fees.models import ADD_ONLY
from tests.isolation.test_academic_tables import refuses
from tests.isolation.test_student_tables import copy


@pytest.fixture
def child(world):
    org = world.org()
    return org, org.fees(org.student(org.academics()))


@pytest.mark.parametrize("table", [*ADD_ONLY, "fee_requests"])
def test_the_past_cannot_be_rewritten(child, table):
    org, _ = child
    statements = [f"DELETE FROM {table}", f"TRUNCATE {table}"]
    if table != "fee_requests":
        statements.append(f"UPDATE {table} SET organization_id = organization_id")
    for statement in statements:
        refuses(org, "permission denied", lambda db, s=statement: db.execute(text(s)))


def test_nothing_is_charged_reversed_or_numbered_twice(child):
    org, c = child
    refuses(org, "uq_fee_entries_charge", lambda db: copy(db, "fee_entries", c.charge))
    other = {"payment_id": c.charge}
    refuses(org, "uq_receipts_position", lambda db: copy(db, "receipts", c.receipt, **other))
    refuses(org, "uq_receipts_payment", lambda db: copy(db, "receipts", c.receipt, position=9))

    def reverse_twice(db):
        undo = {"kind": "reversal", "reverses_id": c.entry, "amount": 50_000}
        copy(db, "fee_entries", c.entry, **undo)
        copy(db, "fee_entries", c.entry, **undo)

    refuses(org, "uq_fee_entries_reverses", reverse_twice)


def test_amounts_have_the_right_sign(child):
    org, c = child
    refuses(org, "ck_fee_entries_amount", lambda db: copy(db, "fee_entries", c.entry, amount=5))
    wrong = {"amount": -5, "attempt": 1}
    refuses(org, "ck_fee_entries_amount", lambda db: copy(db, "fee_entries", c.charge, **wrong))


def test_money_of_one_student_never_settles_the_dues_of_another(child):
    org, c = child
    other = org.fees(org.student(c.setup, "Second Child"))

    def mixed(db):
        db.execute(
            text(
                "INSERT INTO fee_allocations (id, organization_id, school_id, student_id,"
                " payment_id, charge_id, amount, recorded_by) SELECT gen_random_uuid(),"
                " organization_id, school_id, student_id, id, :charge, 1, recorded_by"
                " FROM fee_entries WHERE id = :payment"
            ),
            {"payment": c.entry, "charge": other.charge},
        )

    refuses(org, "fk_fee_allocations_charge", mixed)


def test_nobody_decides_about_their_own_request(child):
    org, _ = child
    own = "UPDATE fee_requests SET status = 'approved', decided_by = asked_by"
    refuses(org, "ck_fee_requests_second_person", lambda db: db.execute(text(own)))
    nobody = "UPDATE fee_requests SET status = 'approved'"
    refuses(org, "ck_fee_requests_decided", lambda db: db.execute(text(nobody)))
