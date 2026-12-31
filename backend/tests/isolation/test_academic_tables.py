"""The database refuses impossible academic data, whatever the application does (R3)."""

from uuid import uuid7

import pytest
from psycopg.types.json import Jsonb
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from erp.core.tenancy import tenant_transaction


@pytest.fixture
def org(world):
    return world.org()


def insert(db, table, **values):
    values = {"id": uuid7(), **values}
    values = {k: Jsonb(v) if isinstance(v, dict) else v for k, v in values.items()}
    names = ", ".join(f'"{n}"' for n in values)
    marks = ", ".join(f":{n}" for n in values)
    db.execute(text(f"INSERT INTO {table} ({names}) VALUES ({marks})"), values)
    return values["id"]


def year(db, org, school=0, start="2027-06-01", end="2028-04-30", status="planned", name="A"):
    return insert(
        db,
        "academic_years",
        organization_id=org.id,
        school_id=org.schools[school].id,
        name=name,
        starts_on=start,
        ends_on=end,
        status=status,
    )


def year_class(db, org, year_id, school=0, name="Class 8"):
    place = {"organization_id": org.id, "school_id": org.schools[school].id}
    board = insert(db, "school_boards", **place, name=f"Board {uuid7()}")
    class_id = insert(db, "classes", **place, board_id=board, name=name, position=1)
    values = {"class_name": name, "board_name": "B", "position": 1}
    return insert(db, "year_classes", **place, year_id=year_id, class_id=class_id, **values)


def section(db, org, year_class_id, school=0, name="A"):
    place = org.schools[school]
    values = {"school_id": place.id, "campus_id": place.campuses[0], "name": name}
    return insert(db, "sections", organization_id=org.id, year_class_id=year_class_id, **values)


def refuses(org, match, work):
    with pytest.raises(DBAPIError, match=match), tenant_transaction(org.id) as db:
        work(db)


def test_years_of_one_school_cannot_overlap(org):
    def overlapping(db):
        year(db, org)
        year(db, org, start="2028-04-30", end="2029-04-30", name="B")

    refuses(org, "ex_academic_years_dates", overlapping)
    with tenant_transaction(org.id) as db:
        year(db, org)
        year(db, org, start="2028-05-01", end="2029-04-30", name="B")
        year(db, org, school=1)


def test_one_current_year_for_each_school(org):
    def two(db):
        year(db, org, status="current")
        year(db, org, start="2028-05-01", end="2029-04-30", name="B", status="current")

    refuses(org, "uq_academic_years_current", two)


def test_terms_cannot_overlap(org):
    def overlapping(db):
        place = {"organization_id": org.id, "year_id": year(db, org)}
        insert(db, "terms", **place, name="1", starts_on="2027-06-01", ends_on="2027-10-01")
        insert(db, "terms", **place, name="2", starts_on="2027-10-01", ends_on="2028-04-01")

    refuses(org, "ex_terms_dates", overlapping)


def test_items_of_different_schools_cannot_be_joined(org):
    def class_in_another_schools_year(db):
        other = year(db, org, school=1)
        year_class(db, org, other, school=0)

    refuses(org, "foreign key", class_in_another_schools_year)

    def section_at_another_schools_campus(db):
        inside = year_class(db, org, year(db, org))
        campus = org.schools[1].campuses[0]
        values = {"school_id": org.schools[0].id, "campus_id": campus, "name": "A"}
        insert(db, "sections", organization_id=org.id, year_class_id=inside, **values)

    refuses(org, "foreign key", section_at_another_schools_campus)


def test_section_names_are_unique_and_one_may_be_unnamed(org):
    for name in ("A", None):

        def twice(db, name=name):
            inside = year_class(db, org, year(db, org))
            section(db, org, inside, name=name)
            section(db, org, inside, name=name)

        refuses(org, "uq_sections_name", twice)


def test_one_class_teacher_on_any_date(org):
    first, second = org.person("teacher", 0), org.person("teacher", 0)

    def teachers(db, start):
        inside = year_class(db, org, year(db, org))
        place = {"organization_id": org.id, "year_class_id": inside}
        place["section_id"] = section(db, org, inside)
        until = {"starts_on": "2027-06-01", "ends_on": "2027-08-31"}
        insert(db, "teacher_assignments", **place, user_id=first.id, **until)
        insert(db, "teacher_assignments", **place, user_id=second.id, starts_on=start)

    refuses(org, "ex_teacher_assignments_class", lambda db: teachers(db, "2027-08-31"))
    with tenant_transaction(org.id) as db:
        teachers(db, "2027-09-01")


def test_a_closed_list_of_values(org):
    refuses(org, "ck_academic_years_status", lambda db: year(db, org, status="finished"))
    refuses(org, "ck_academic_years_dates", lambda db: year(db, org, end="2027-05-01"))
