"""Nothing about a child reaches logs or addresses, and every action leaves an event."""

import json
import logging

from sqlalchemy import text

from erp.core.logging import JsonFormatter
from tests.factories import student_bodies, student_files
from tests.isolation.test_all_operations import all_operations
from tests.student_api import Records, day

TAGS = {
    "Students",
    "Guardians",
    "Admissions",
    "Places in classes",
    "Import and download",
    "Documents and consents",
    "Student settings and houses",
}
# Searches and previews change nothing.
READS = {"searchStudents", "checkDuplicates", "searchGuardians"}


def test_no_private_text_in_logs_or_addresses(app, world):
    org = world.org()
    lines = []

    class Collect(logging.Handler):
        def emit(self, record):
            lines.append(JsonFormatter().format(record))

    collector, root = Collect(), logging.getLogger()
    previous = root.level
    root.addHandler(collector)
    root.setLevel(logging.INFO)
    try:
        admin = Records(org, org.person("school_administrator", 0))
        _, _, a = admin.ready("A")
        child = admin.add("Zebrina Private", section_id=a["id"])
        admin.names(text="Zebrina")
        admin.names(text="98765")
        admin.get(f"/sections/{a['id']}/students")
        admin.call("POST", f"/schools/{admin.school_id}/students", {"full_name": "Zebrina"}, 422)
        admin.student(child)
    finally:
        root.removeHandler(collector)
        root.setLevel(previous)
    joined = json.dumps(lines).lower()
    assert "zebrina" not in joined and "98765" not in joined and "meena" not in joined
    for item in app.openapi()["paths"].values():
        for op in item.values():
            if op["tags"][0] in TAGS:
                names = {p["name"] for p in op.get("parameters", []) if p["in"] == "query"}
                assert names <= {"on", "to_year_id"}, op["operationId"]


def test_every_change_viewing_and_download_leaves_an_event(app, world):
    """SC-006. Each operation runs on a fresh, complete student."""
    org = world.org()
    owner = org.person("organization_administrator")
    tags = {
        op["operationId"]: op["tags"][0]
        for item in app.openapi()["paths"].values()
        for op in item.values()
    }
    watched = {"getRestrictedDetails", "downloadDocument"}
    special = {  # shown with their event by the tests of their own stories
        "cancelLeaving",
        "setTransferCertificate",
        "readmitStudent",
        "transferStudent",
        "promoteStudents",
        "moveStudent",
        "removePlace",
        "deleteStudent",
        "removeGuardian",
        "enrolStudents",
        "startImport",
        "confirmImport",
        "setStudentPhoto",
        "deleteHouse",
        "downloadDocument",
        "createStudent",
    }
    checked = set()
    for operation, method, path in all_operations(app):
        if tags[operation] not in TAGS or operation in READS | special:
            continue
        if method == "GET" and operation not in watched:
            continue
        setup = org.academics(start=len(checked) + 1, status="planned")
        child = org.student(setup)
        body = student_bodies(child).get(operation)
        if operation == "exportStudents":
            body = {"filter": {}, "columns": ["admission_number"]}
        if operation == "updateStudentSettings":
            body = {"version": 0, "number_digits": 5}
        if body and body.get("name") == "Taken over":
            body["name"] = f"Changed by {operation}"
        if operation == "updateAdmission":
            body = {"version": 1, "house_id": None}
        if operation == "recordLeaving":
            body["last_day"] = str(setup.last)
        ids = {**child.ids, "school_id": setup.school_id, "section_id": setup.section_id}
        sent = student_files(child).get(operation) or {"json": body}
        before = len(org.events())
        answer = owner.browser.request(method, path.format(**ids), **sent)
        assert answer.status_code < 300, (operation, answer.text)
        new = org.events()[before:]
        assert new and all(e.actor_user_id == owner.id for e in new), operation
        assert all(e.school_id for e in new), operation
        checked.add(operation)
    assert len(checked) >= 20


def test_a_closed_year_keeps_its_students(app, world):
    """FR-016, FR-026: no operation changes places, choices or roll numbers of a closed year."""
    from erp.core.tenancy import tenant_transaction

    org = world.org()
    setup = org.academics(status="closed")
    child = org.student(setup)
    owner = org.person("organization_administrator")

    def contents():
        with tenant_transaction(org.id) as db:
            return [
                str(r)
                for table in ("enrolments", "subject_choices", "chosen_subjects")
                for r in db.execute(text(f"SELECT * FROM {table} ORDER BY 1"))
            ]

    before = contents()
    bodies = student_bodies(child)
    ids = {**child.ids, "section_id": setup.section_id}
    refused = (
        "enrolStudents",
        "moveStudent",
        "updatePlace",
        "removePlace",
        "giveRollNumbers",
        "setChoices",
        "recordLeaving",
        "shareOutHouses",
    )
    paths = {op: (method, path) for op, method, path in all_operations(app)}
    for operation in refused:
        method, path = paths[operation]
        body = bodies.get(operation)
        answer = owner.browser.request(method, path.format(**ids), json=body)
        assert answer.status_code == 409, (operation, answer.text)
        assert answer.json()["code"] == "year_closed", operation
        assert contents() == before, operation
    assert day()
