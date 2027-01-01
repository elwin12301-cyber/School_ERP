"""Every operation leaves an event and stops at closed places (FR-025, FR-026, SC-006)."""

from erp.core.tenancy import tenant_transaction
from erp.modules.exams import routes_setup
from tests.factories import KEY, attendance_query, fee_bodies
from tests.isolation.test_all_operations import all_operations
from tests.student_api import day

EXAMS = {r.operation_id for r in routes_setup.router.routes}  # they also use the tag "Setup"
TAGS = {"Setup", "Charges", "Accounts", "Requests", "Following up", "Day and reports"}


def changing(app):
    tags = {
        op["operationId"]: "Exams" if op["operationId"] in EXAMS else op["tags"][0]
        for item in app.openapi()["paths"].values()
        for op in item.values()
    }
    files = {"downloadFeeReport", "downloadOverdueFees"}
    for operation, method, path in all_operations(app):
        if tags[operation] in TAGS and (method != "GET" or operation in files):
            yield operation, method, path


def body_for(operation, child, org):
    body = fee_bodies(child).get(operation)
    if operation == "copyFeePlan":
        years = int(child.setup.year_id.int % 1000) + 50
        body = {**body, "to_year_id": str(org.academics(start=years, status="planned").year_id)}
    if operation == "setInstalments":
        part = {"id": str(child.instalment), "name": "Renamed", "due_on": str(child.setup.first)}
        body = {**body, "instalments": [part]}
    if operation == "closeOwnFeeDay":  # the owner has collected one rupee in this test
        body = {**body, "expected_cash": 100, "counted_cash": 100}
    if operation in (
        "createFeeHead",
        "createConcessionKind",
        "updateFeeHead",
        "updateConcessionKind",
    ):
        body = {**body, "name": f"By {operation}"}
    return body


def test_every_change_and_download_leaves_an_event(app, world):
    org = world.org()
    owner = org.person("organization_administrator")
    skipped = {
        "useAdvance",  # these need an account in a certain state, and are shown in their stories
        "askFeeRequest",
        "withdrawFeeRequest",
        "applyFeePlan",
    }
    checked = 0
    for number, (operation, method, path) in enumerate(changing(app)):
        if operation in skipped:
            continue
        child = org.fees(org.student(org.academics(start=number + 1, status="planned")))
        ids = {**child.ids, "school_id": child.setup.school_id, "campus_id": child.setup.campus_id}
        ids |= {"year_id": child.setup.year_id, "class_id": child.setup.class_id}
        before = len(org.events())
        address = path.format(**ids) + attendance_query(operation, child.setup)
        body = body_for(operation, child, org)
        headers = {"Idempotency-Key": f"{KEY['Idempotency-Key']}-{number}"}
        answer = owner.browser.request(method, address, json=body, headers=headers)
        assert answer.status_code < 300, (operation, answer.text)
        new = org.events()[before:]
        assert new and all(e.actor_user_id == owner.id and e.school_id for e in new), operation
        checked += 1
    assert checked >= 17


def test_nothing_is_recorded_at_an_inactive_campus(app, world):
    from sqlalchemy import text

    org = world.org()
    child = org.fees(org.student(org.academics()))
    owner = org.person("organization_administrator")
    with tenant_transaction(org.id) as db:
        campus = {"c": child.setup.campus_id}
        db.execute(text("UPDATE campuses SET status = 'inactive' WHERE id = :c"), campus)
    bodies = fee_bodies(child)
    url = f"/students/{child.student}"
    for path, operation in (
        ("/fee-payments", "collectFees"),
        (f"{url}/fee-charges", "addSingleCharge"),
        (f"{url}/fee-requests", "askFeeRequest"),
        (f"/fee-requests/{child.fee_request}/decision", "decideFeeRequest"),
    ):
        answer = owner.browser.post(path, json=bodies[operation], headers=KEY)
        assert answer.status_code == 409, (operation, answer.text)
    assert owner.browser.get(f"{url}/fees").status_code == 200
    assert day()
