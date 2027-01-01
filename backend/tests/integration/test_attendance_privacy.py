"""Events, hidden values and closed years for every attendance operation (FR-013, FR-026)."""

from sqlalchemy import text

from erp.core.tenancy import tenant_transaction
from erp.modules.attendance.models import TABLES
from tests.attendance_api import Attendance
from tests.factories import attendance_bodies, attendance_query
from tests.isolation.test_all_operations import all_operations

TAGS = {"Registers", "Daily overview", "Leave", "School days"}


def changing(app):
    tags = {
        op["operationId"]: op["tags"][-1]
        for item in app.openapi()["paths"].values()
        for op in item.values()
    }
    for operation, method, path in all_operations(app):
        if tags[operation] in TAGS and (method != "GET" or operation == "downloadMonthRegister"):
            yield operation, method, path


def test_every_change_and_download_leaves_an_event(app, world):
    org = world.org()
    owner = org.person("organization_administrator")
    checked = 0
    for number, (operation, method, path) in enumerate(changing(app)):
        setup = org.academics(start=-number, status="reopened")
        child = org.attendance(org.student(setup))
        body = attendance_bodies(child).get(operation)
        if operation in ("cancelLeave", "recordLeave"):
            body["reason"] = "a reason"
        if operation == "updateAttendanceSettings":
            body = {"version": 0, "edit_days": 7}
        ids = {**child.ids, "school_id": setup.school_id, "year_id": setup.year_id}
        ids |= {"section_id": setup.section_id, "on": setup.first}
        before = len(org.events())
        address = path.format(**ids) + attendance_query(operation, setup)
        answer = owner.browser.request(method, address, json=body)
        assert answer.status_code < 300, (operation, answer.text)
        new = org.events()[before:]
        assert new and all(e.actor_user_id == owner.id and e.school_id for e in new), operation
        checked += 1
    assert checked == 11


def test_a_closed_year_never_changes(app, world):
    org = world.org()
    setup = org.academics(status="closed")
    child = org.attendance(org.student(setup))
    owner = org.person("organization_administrator")
    bodies = attendance_bodies(child)
    bodies["recordLeave"] |= {"first_day": str(setup.first), "last_day": str(setup.first)}
    bodies["recordLeave"]["reason"] = "a reason"

    def contents():
        with tenant_transaction(org.id) as db:
            return {
                t: [str(r) for r in db.execute(text(f"SELECT * FROM {t} ORDER BY 1, 2, 3"))]
                for t in TABLES
                if t not in ("attendance_settings", "leaves")
            }

    before = contents()
    refused = {"saveRegister", "recordAbsenceContact", "recordLeave", "setWeeklyDaysOff"}
    refused |= {"addCalendarDay", "updateCalendarDay", "deleteCalendarDay"}
    for operation, method, path in changing(app):
        ids = {**child.ids, "school_id": setup.school_id, "year_id": setup.year_id}
        ids |= {"section_id": setup.section_id, "on": setup.first}
        address = path.format(**ids) + attendance_query(operation, setup)
        answer = owner.browser.request(method, address, json=bodies.get(operation))
        if operation in refused:
            assert answer.status_code == 409, (operation, answer.text)
            assert answer.json()["code"] == "year_closed", operation
        assert contents() == before, operation


def test_the_history_hides_attendance(world):
    org = world.org()
    admin = Attendance(org, org.person("school_administrator", 0)).school("Zebrina Private")
    admin.mark(Zebrina="absent")
    kid = admin.kids["Zebrina Private"]["id"]
    body = {"first_day": "2030-01-01", "last_day": "2030-01-01", "kind": "illness"}
    admin.call("POST", f"/students/{kid}/leaves", {**body, "asked_by": "Hidden Aunt"}, 201)
    reader = admin.as_person(org.person(org.custom_role("audit.view"), 0))
    shown = reader.browser.get("/audit-events?limit=100").text
    for private in ("Zebrina", "absent 1", "Hidden Aunt", "illness"):
        assert private not in shown
    assert "attendance.marked" in shown and "leave.recorded" in shown
    assert "Hidden Aunt" in admin.browser.get("/audit-events?limit=100").text


def test_no_staff_card_or_biometric_data(app):
    """FR-023, FR-029."""
    with tenant_transaction_columns() as columns:
        words = ("staff", "teacher_id", "card", "finger", "face", "biometric", "rfid")
        assert columns and not [c for c in columns if any(w in c for w in words)]


def tenant_transaction_columns():
    from contextlib import nullcontext

    from erp.core.models import metadata

    return nullcontext([c.name for t in TABLES for c in metadata.tables[t].columns])
