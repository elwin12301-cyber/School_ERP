"""Story 4: every scoped operation, tried from the wrong school and campus (FR-026, SC-003)."""

import pytest

from erp.modules.admissions.models import TABLES as ADMISSION_TABLES
from erp.modules.communication.models import TABLES as COMM_TABLES
from erp.modules.hr.models import TABLES as HR_TABLES
from tests.factories import (
    KEY,
    academic_bodies,
    academic_ids,
    admission_bodies,
    admission_files,
    attendance_bodies,
    attendance_query,
    comm_bodies,
    comm_files,
    exam_bodies,
    exam_query,
    fee_bodies,
    hr_bodies,
    hr_files,
    hr_ids,
    library_bodies,
    library_query,
    portal_bodies,
    student_bodies,
    student_files,
    transport_bodies,
    transport_files,
    transport_query,
)
from tests.isolation.test_all_operations import (
    ACADEMIC_TABLES,
    ATTENDANCE_TABLES,
    EXAM_TABLES,
    FEE_TABLES,
    PAYMENT_TABLES,
    PORTAL_TABLES,
    STUDENT_TABLES,
    TRANSPORT_TABLES,
    all_operations,
    state,
)


@pytest.fixture
def org(world):
    return world.org()


def test_every_operation_with_an_identifier(app, org):
    """A school administrator acts on people and places at another school of the same group."""
    actor = org.person("school_administrator", 0)
    target = org.person("teacher", 1)
    assignment = target.browser.get("/me").json()["assignments"][0]["id"]
    other = org.schools[1]
    setup = org.academics(1)
    record, own = (
        org.comm(
            org.hr(
                org.admissions(org.portal(org.exams(org.fees(org.attendance(org.student(setup))))))
            )
        ),
        org.academics(0),
    )
    org.transport(record)
    org.library(record)
    mine = org.admissions(org.portal(org.exams(org.fees(org.student(own, "Own Child")))))
    forms = student_files(mine) | admission_files() | hr_files() | comm_files() | transport_files()
    ids = {
        **academic_ids(setup),
        **record.ids,
        "on": setup.first,
        "school_id": other.id,
        "campus_id": other.campuses[0],
        "user_id": target.id,
        "assignment_id": assignment,
        "role_id": org.custom_role("school.view"),
        "session_id": target.id,
        "organization_id": org.id,
        "way": "sms",
        "event": "absence",
    }
    bodies = {
        **academic_bodies(own, actor),
        **student_bodies(mine),
        **attendance_bodies(mine),
        **fee_bodies(mine),
        **exam_bodies(mine),
        **portal_bodies(mine),
        **admission_bodies(mine),
        **hr_bodies(mine),
        **comm_bodies(record),
        **transport_bodies(record),
        **library_bodies(record),
        "createCampus": {"name": "New"},
        "updateCampus": {"name": "New"},
        "updateSchool": {"name": "New"},
        "updateUser": {"full_name": "New"},
        "updateRole": {"name": "New", "permissions": []},
        "assignRole": org.scope_json(org.role("teacher"), 0),
        "resetUserMfa": {"reason": "testing"},
    }
    checked = []
    before = state(org)
    provider = {"receiveProviderMessage", "returnFromProvider"}  # no person, so no place
    public = {
        "sendApplication",
        "sendEnquiry",
        "getMyReceipt",
        "getApplicantPayment",
    }  # not a matter of a staff member's place
    for operation, method, path in all_operations(app):
        if "{" in path and not path.startswith("/platform") and operation not in provider | public:
            if path.startswith("/teacher-assignments"):
                ids["assignment_id"] = setup.assignment_id
            if path.startswith("/applicant-documents"):
                ids["document_id"] = record.ids["applicant_document_id"]
            sent = forms.get(operation) or {"json": bodies.get(operation)}
            wanted = attendance_query(operation, setup) or exam_query(operation, record.ids)
            wanted = wanted or transport_query(operation, setup.year_id)
            wanted = wanted or library_query(operation, setup.first)
            answer = actor.browser.request(
                method, path.format(**ids | hr_ids(path, record)) + wanted, headers=KEY, **sent
            )
            assert answer.status_code in (403, 404), (operation, answer.status_code, answer.text)
            checked.append(operation)
    assert len(checked) >= 15
    kept = (
        *ACADEMIC_TABLES, *STUDENT_TABLES, *ATTENDANCE_TABLES, *FEE_TABLES, *EXAM_TABLES,
        *PORTAL_TABLES, *PAYMENT_TABLES, *ADMISSION_TABLES,
        *HR_TABLES, *COMM_TABLES, *TRANSPORT_TABLES,
    )  # fmt: skip
    now = state(org)
    assert [t for t in kept if now[t] != before[t]] == []
    assert target.browser.get("/me").status_code == 200


def test_lists_show_only_the_actors_school(org):
    actor = org.person("school_administrator", 0)
    here, elsewhere = org.person("teacher", 0, 1), org.person("teacher", 1)
    people = {u["id"] for u in actor.browser.get("/users").json()["items"]}
    assert people == {str(actor.id), str(here.id)}
    assert str(elsewhere.id) not in people
    assert [s["id"] for s in actor.browser.get("/schools").json()] == [str(org.schools[0].id)]


def test_campus_roles_stop_at_the_campus(org):
    keeper = org.person(org.custom_role("school.view", "campus.manage"), 0, 0)
    first, second = org.schools[0].campuses
    assert keeper.browser.patch(f"/campuses/{first}", json={"name": "Mine"}).status_code == 200
    assert keeper.browser.patch(f"/campuses/{second}", json={"name": "X"}).status_code == 404
    url = f"/schools/{org.schools[0].id}/campuses"
    assert keeper.browser.post(url, json={"name": "X"}).status_code == 403
    shown = keeper.browser.get("/schools").json()
    assert [c["id"] for c in shown[0]["campuses"]] == [str(first)]


def test_a_school_role_covers_a_campus_added_later(org):
    owner = org.person("organization_administrator")
    actor = org.person("school_administrator", 0)
    url = f"/schools/{org.schools[0].id}/campuses"
    new = owner.browser.post(url, json={"name": "Later"}).json()
    answer = actor.browser.patch(f"/campuses/{new['id']}", json={"name": "Renamed"})
    assert answer.status_code == 200


def test_different_roles_at_two_campuses(org):
    role = org.custom_role("school.view", "campus.manage")
    person = org.person(role, 0, 0)
    owner = org.person("organization_administrator")
    viewer = org.scope_json(org.role("teacher"), 0, 1)
    owner.browser.post(f"/users/{person.id}/assignments", json=viewer)
    first, second = org.schools[0].campuses
    owner.browser.post(f"/users/{person.id}/reset-mfa", json={"reason": "not needed"})
    shown = person.browser.get("/me")
    assert shown.status_code == 401  # the MFA reset ended the session
    again = org.person(role, 0, 0)
    owner.browser.post(f"/users/{again.id}/assignments", json=viewer)
    assert again.browser.patch(f"/campuses/{first}", json={"name": "A"}).status_code == 200
    assert again.browser.patch(f"/campuses/{second}", json={"name": "B"}).status_code == 403


def test_trying_to_reach_a_hidden_colleague_is_recorded(org):
    """The answer is the same as for an invented person, but the history shows the attempt."""
    owner = org.person("organization_administrator")
    actor = org.person("school_administrator", 0)
    invented = "01a2c29f-0000-7000-8000-000000000000"
    role = org.scope_json(org.role("teacher"), 0)
    for path, body in (("reset-access", None), ("assignments", role)):
        real = actor.browser.post(f"/users/{owner.id}/{path}", json=body)
        unknown = actor.browser.post(f"/users/{invented}/{path}", json=body)
        assert real.status_code == unknown.status_code == 404
        assert {**real.json(), "request_id": ""} == {**unknown.json(), "request_id": ""}
    query = f"/audit-events?action=access.denied&target_id={owner.id}"
    events = owner.browser.get(query).json()["items"]
    assert len(events) == 2
    assert {e["result"] for e in events} == {"denied"}
    # The actor's own history does not reveal that the person exists.
    assert actor.browser.get(query).json()["items"] == []
