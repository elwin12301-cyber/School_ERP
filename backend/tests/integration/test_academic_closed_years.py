"""A closed year can be read and never changed (FR-005, FR-022, SC-005)."""

import time as real_time
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import text

from erp.core.tenancy import tenant_transaction
from tests.academic_api import Setup
from tests.factories import academic_bodies, academic_ids
from tests.isolation.test_all_operations import all_operations

TAGS = {
    "Years",
    "Boards, classes and subjects",
    "Classes in a year",
    "Sections",
    "Teaching",
}
# These change what the school shares, so they may succeed. The closed year must stay the same.
SHARED = {
    "createAcademicYear",
    "copyAcademicYear",
    "createBoard",
    "updateBoard",
    "deleteBoard",
    "createClasses",
    "orderClasses",
    "updateClass",
    "deleteClass",
    "createSubjects",
    "updateSubject",
    "deleteSubject",
}
REOPENS = {"reopenAcademicYear"}
ROWS = {
    "academic_years": "id = :y",
    "terms": "year_id = :y",
    "year_classes": "year_id = :y",
    "class_subjects": "year_class_id IN (SELECT id FROM year_classes WHERE year_id = :y)",
    "subject_combinations": "year_class_id IN (SELECT id FROM year_classes WHERE year_id = :y)",
    "combination_subjects": "year_class_id IN (SELECT id FROM year_classes WHERE year_id = :y)",
    "sections": "year_class_id IN (SELECT id FROM year_classes WHERE year_id = :y)",
    "teacher_assignments": "year_class_id IN (SELECT id FROM year_classes WHERE year_id = :y)",
}


def contents(org, year_id):
    with tenant_transaction(org.id) as db:
        found = {
            table: [
                str(r)
                for r in db.execute(
                    text(f"SELECT * FROM {table} WHERE {rule} ORDER BY 1, 2, 3"), {"y": year_id}
                )
            ]
            for table, rule in ROWS.items()
        }
    assert all(found.values())  # an empty table would prove nothing
    return found


@pytest.fixture
def org(world):
    return world.org()


def changing(app):
    tags = {
        op["operationId"]: op["tags"][0]
        for item in app.openapi()["paths"].values()
        for op in item.values()
    }
    for operation, method, path in all_operations(app):
        if method != "GET" and tags[operation] in TAGS:
            yield operation, method, path


def test_every_change_to_a_closed_year_is_refused(app, org):
    year = org.academics(status="closed")
    owner = org.person("organization_administrator")
    ids = {**academic_ids(year), "assignment_id": year.assignment_id}
    bodies = academic_bodies(year, year.teacher)
    before = contents(org, year.year_id)
    refused = 0
    for operation, method, path in changing(app):
        if operation in REOPENS:
            continue
        answer = owner.browser.request(method, path.format(**ids), json=bodies.get(operation))
        if operation in SHARED:
            assert answer.status_code < 500 and answer.status_code != 422, (operation, answer.text)
        else:
            assert answer.status_code == 409, (operation, answer.status_code, answer.text)
            assert answer.json()["code"] in ("year_closed", "status_conflict"), operation
            refused += 1
        assert contents(org, year.year_id) == before, operation
    assert refused == 15


def test_a_closed_year_can_be_read(app, org):
    year = org.academics(status="closed")
    reader = Setup(org, org.person("school_administrator", 0))
    shown = reader.get(f"/academic-years/{year.year_id}")
    assert shown["status"] == "closed"
    assert shown["terms"][0]["name"] == "Term 1"
    assert reader.get(f"/academic-years/{year.year_id}/progress")["classes"] == 1


def test_corrections_after_reopening_until_it_is_closed_again(org):
    year = org.academics(status="closed")
    owner = Setup(org, org.person("organization_administrator"))
    school = Setup(org, org.person("school_administrator", 0))
    url = f"/academic-years/{year.year_id}"
    school.refused("PATCH", url, {"version": 1, "name": "X"}, 409, "year_closed")
    owner.call("POST", f"{url}/reopen", {"reason": "Wrong name"})
    fixed = school.call("PATCH", url, {"version": 2, "name": "Fixed"})
    owner.call("POST", f"{url}/close")
    school.refused("PATCH", url, {"version": fixed["version"] + 1}, 409, "year_closed")
    assert [len(org.events(f"academic_year.{a}")) for a in ("reopened", "closed")] == [1, 1]


def test_a_change_waiting_while_the_year_closes_is_refused(app, org):
    """The change has already seen an open year when another person closes it."""
    year = org.academics()
    owner = org.person("organization_administrator")
    ids = {**academic_ids(year), "assignment_id": year.assignment_id}
    bodies = academic_bodies(year, year.teacher)
    before = contents(org, year.year_id)
    raced = 0
    for operation, method, path in changing(app):
        if operation in SHARED | REOPENS:
            continue
        with ThreadPoolExecutor(1) as pool:
            with tenant_transaction(org.id) as db:
                key = {"k": f"academics:{year.school_id}"}
                db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), key)
                set_status(db, year.year_id, "closed")
                answer = pool.submit(
                    owner.browser.request,
                    method,
                    path.format(**ids),
                    json=bodies.get(operation),
                )
                wait_for_a_queue(db, answer)
            result = answer.result(10)
        assert result.status_code == 409, (operation, result.text)
        assert result.json()["code"] in ("year_closed", "status_conflict"), operation
        with tenant_transaction(org.id) as db:
            set_status(db, year.year_id, "current")
        after = contents(org, year.year_id)
        # Reopening it for the next round touches the time of the last change, and nothing else.
        after["academic_years"] = before["academic_years"]
        assert after == before, operation
        raced += 1
    assert raced == 15


def set_status(db, year_id, status):
    db.execute(
        text("UPDATE academic_years SET status = :s WHERE id = :y"), {"s": status, "y": year_id}
    )


def wait_for_a_queue(db, answer):
    waiting = text("SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND NOT granted")
    for _ in range(500):
        if db.scalar(waiting):
            return
        assert not answer.done(), answer.result().text
        real_time.sleep(0.01)
    raise AssertionError("the request never waited")
