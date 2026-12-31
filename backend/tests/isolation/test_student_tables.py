"""The database refuses impossible student data, whatever the application does (R2, R3)."""

import pytest

from erp.core.tenancy import tenant_transaction
from tests.isolation.test_academic_tables import insert, refuses


@pytest.fixture
def org(world):
    return world.org()


def copy(db, table, id_, **changes):
    """Another row like an existing one."""
    from sqlalchemy import text

    row = db.execute(text(f"SELECT * FROM {table} WHERE id = :i"), {"i": id_}).mappings().one()
    values = {k: v for k, v in row.items() if k != "id"}
    return insert(db, table, **{**values, **changes})


def test_one_place_and_one_stay_on_any_day(org):
    setup = org.academics()
    child = org.student(setup)
    refuses(org, "ex_enrolments_place", lambda db: copy(db, "enrolments", child.enrolment))
    stay = {"number_key": "other", "latest": False}
    refuses(org, "ex_admissions_dates", lambda db: copy(db, "admissions", child.admission, **stay))


def test_numbers_belong_to_one_student(org):
    setup = org.academics()
    first, second = org.student(setup), org.student(setup)

    def same_roll(db):
        from sqlalchemy import text

        for child in (first, second):
            db.execute(
                text("UPDATE enrolments SET roll_number = 5 WHERE id = :i"), {"i": child.enrolment}
            )

    refuses(org, "ex_enrolments_roll", same_roll)

    def same(column):
        def change(db):
            from sqlalchemy import text

            db.execute(text(f"UPDATE admissions SET {column} = 'x', last_day = joined_on"))

        return change

    refuses(org, "uq_admissions_number", same("number_key"))
    refuses(org, "uq_admissions_certificate", same("certificate_key"))


def test_one_main_contact_and_only_own_classes_and_schools(org):
    setup, other = org.academics(), org.academics(1)
    child, foreign = org.student(setup), org.student(other)
    another = {"guardian_id": foreign.guardian}
    refuses(
        org, "uq_guardian_links_main", lambda db: copy(db, "guardian_links", child.link, **another)
    )
    house = {"house_id": foreign.house}

    def move_house(db):
        from sqlalchemy import text

        db.execute(
            text("UPDATE admissions SET house_id = :house_id WHERE id = :i"),
            {**house, "i": child.admission},
        )

    refuses(org, "fk_admissions_house", move_house)

    def foreign_combination(db):
        from sqlalchemy import text

        year_class = db.scalar(
            text("SELECT year_class_id FROM sections WHERE id = :s"), {"s": setup.section_id}
        )
        insert(
            db,
            "subject_choices",
            organization_id=org.id,
            student_id=child.student,
            year_class_id=year_class,
            combination_id=other.combination_id,
        )

    refuses(org, "fk_subject_choices_combination", foreign_combination)
    with tenant_transaction(org.id):
        pass
