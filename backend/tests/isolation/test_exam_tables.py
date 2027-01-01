"""The database protects results, whatever the application does (FR-008, FR-016, FR-020, FR-033)."""

import pytest
from sqlalchemy import text

from erp.modules.exams.models import ADD_ONLY
from tests.isolation.test_academic_tables import refuses
from tests.isolation.test_student_tables import copy


@pytest.fixture
def child(world):
    org = world.org()
    return org, org.exams(org.student(org.academics()))


@pytest.mark.parametrize("table", [*ADD_ONLY, "result_corrections"])
def test_what_was_issued_cannot_be_rewritten(child, table):
    org, _ = child
    statements = [f"DELETE FROM {table}", f"TRUNCATE {table}"]
    if table != "result_corrections":
        statements.append(f"UPDATE {table} SET organization_id = organization_id")
    for statement in statements:
        refuses(org, "permission denied", lambda db, s=statement: db.execute(text(s)))


@pytest.mark.parametrize(
    ("change", "rule"),
    [
        ("value = NULL", "ck_exam_marks_value"),
        ("value = -1", "ck_exam_marks_value"),
        ("state = 'absent'", "ck_exam_marks_value"),
        ("state = 'zero', value = NULL", "ck_exam_marks_state"),
    ],
)
def test_impossible_marks(child, change, rule):
    org, _ = child
    refuses(org, rule, lambda db: db.execute(text(f"UPDATE exam_marks SET {change}")))


def test_rows_of_different_classes_cannot_be_linked(world, child):
    org, c = child
    other = org.exams(org.student(org.academics(1)))
    part = text("UPDATE exam_marks SET exam_part_id = :p WHERE student_id = :s")
    values = {"p": other.ids["part_id"], "s": c.student}
    refuses(org, "fk_exam_marks_part", lambda db: db.execute(part, values))
    sheet = text("UPDATE mark_sheets SET section_id = :p WHERE id = :s")
    values = {"p": other.setup.section_id, "s": c.ids["sheet_id"]}
    refuses(org, "fk_mark_sheets_section", lambda db: db.execute(sheet, values))


def test_a_revision_needs_a_correction_and_a_new_number(child):
    org, c = child
    card = c.ids["report_card_id"]
    refuses(org, "uq_report_cards_revision", lambda db: copy(db, "report_cards", card))
    refuses(org, "ck_report_cards_corr", lambda db: copy(db, "report_cards", card, revision=2))


def test_nobody_decides_about_their_own_correction(child):
    org, c = child
    own = "UPDATE result_corrections SET status = 'approved', decided_by = asked_by"
    refuses(org, "ck_result_corrections_second_person", lambda db: db.execute(text(own)))
    nobody = "UPDATE result_corrections SET status = 'approved'"
    refuses(org, "ck_result_corrections_decided", lambda db: db.execute(text(nobody)))
    again = c.ids["correction_id"]
    refuses(org, "uq_result_corrections_waiting", lambda db: copy(db, "result_corrections", again))
