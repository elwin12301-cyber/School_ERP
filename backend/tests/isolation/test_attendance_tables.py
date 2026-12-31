"""The database refuses impossible attendance, whatever the application does."""

import pytest

from tests.isolation.test_academic_tables import refuses
from tests.isolation.test_student_tables import copy


@pytest.fixture
def org(world):
    return world.org()


def test_one_register_a_day_and_no_double_leave(org):
    child = org.attendance(org.student(org.academics()))
    refuses(org, "uq_registers_day", lambda db: copy(db, "registers", child.register))
    refuses(org, "ex_leaves_dates", lambda db: copy(db, "leaves", child.leave))


def test_items_of_different_schools_cannot_be_joined(org):
    child = org.attendance(org.student(org.academics()))
    other = org.academics(1)
    foreign = {"section_id": other.section_id, "on": "2030-01-01"}
    refuses(
        org, "fk_registers_section", lambda db: copy(db, "registers", child.register, **foreign)
    )
    year = {"year_id": other.year_id, "on": "2030-01-01"}
    refuses(org, "fk_registers_year", lambda db: copy(db, "registers", child.register, **year))
    campus = {"campus_id": other.campus_id}
    refuses(
        org, "fk_calendar_days_campus", lambda db: copy(db, "calendar_days", child.day, **campus)
    )
