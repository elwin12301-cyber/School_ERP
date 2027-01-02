"""Story 2: every operation, tried by one customer against another (FR-008, SC-003).

Each operation must have a case here. An operation added without one fails the test run.
"""

from uuid import uuid7

import pytest

from erp.core.request_context import OPEN_ACCESS
from erp.modules.admissions.models import TABLES as ADMISSION_TABLES
from erp.modules.attendance.models import TABLES as ATTENDANCE_TABLES
from erp.modules.communication.models import TABLES as COMM_TABLES
from erp.modules.exams.models import TABLES as EXAM_TABLES
from erp.modules.fees.models import TABLES as FEE_TABLES
from erp.modules.hr.models import TABLES as HR_TABLES
from erp.modules.library.models import TABLES as LIBRARY_TABLES
from erp.modules.payments.models import TABLES as PAYMENT_TABLES
from erp.modules.portal.models import TABLES as PORTAL_TABLES
from erp.modules.students.models import TABLES as STUDENT_TABLES
from erp.modules.transport.models import TABLES as TRANSPORT_TABLES
from tests.factories import (
    KEY,
    NEW_PASSWORD,
    PASSWORD,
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
    onboarding,
    portal_bodies,
    student_bodies,
    student_files,
    transport_bodies,
    transport_files,
    transport_query,
)

# Operations that take no identifier: they can only ever act on the caller's own organization or
# account. Their answers are checked for the other customer's data instead.
LISTS = {
    "getSignInContext",
    "getMe",
    "listSessions",
    "listSignIns",
    "getOrganization",
    "getLogo",
    "listSchools",
    "listUsers",
    "listPermissions",
    "listRoles",
    "listAuditEvents",
    "getAcademicSuggestions",
    "listOwnTeaching",
    "listOwnRegisters",
    "listOwnMarkSheets",
    "getFamily",
    "listApplySchools",
    "listMyCirculars",
    "listMyTrips",
    "getMyLibrary",
    "listFamilyCirculars",
    "listMyThreads",
    "listThreadContacts",
    "getMyPreferences",
    "getFamilyPreferences",
}
# Changes to the caller's own account or organization, with no way to name another one. Tokens and
# codes from another customer are covered by test_foreign_tokens.
OWN_ONLY = {
    "getMyStaffRecord",
    "askStaffCorrection",
    "getMyLeave",
    "askLeave",
    "getMyBalances",
    "listMySlips",
    "countMyLeave",
    "listMyStaffDocuments",
    "signIn",
    "verifyMfa",
    "signOut",
    "requestPasswordReset",
    "startGoogle",
    "googleCallback",
    "updateMe",
    "reauthenticate",
    "changePassword",
    "startMfa",
    "confirmMfa",
    "replaceRecoveryCodes",
    "disableMfa",
    "unlinkGoogle",
    "endAllSessions",
    "updateOrganization",
    "uploadLogo",
    "createSchool",
    "createRole",
    "readPortalNotice",
    "saveMyPreferences",
    "saveFamilyPreferences",
    # A family's own application, which only its own session opens.
    "closeApplication",
    "getMyApplication",
    "addMyDocument",
    "answerOffer",
    "startApplicantPayment",
    "withdrawMyApplication",
}
ACADEMIC_TABLES = (
    "academic_years",
    "terms",
    "school_boards",
    "classes",
    "subjects",
    "year_classes",
    "class_subjects",
    "subject_combinations",
    "combination_subjects",
    "sections",
    "teacher_assignments",
)
# Searches without an identifier, with a body that would find the other customer's student.
SEARCHES = {
    "searchStudents": {"text": "Private"},
    "searchGuardians": {"text": "Parent"},
    "exportStudents": {"filter": {"text": "Private"}, "columns": ["admission_number"]},
}
# A payment names its students inside the request.
PAYMENTS = {"collectFees"}
FOREIGN_TOKENS = {"resetPassword", "acceptInvitation", "verifyEmail", "completeGoogle"} | {
    "checkPortalLetter",
    "usePortalLetter",
    "openApplication",
}

BODIES = {
    "updateSchool": {"name": "Taken over"},
    "createCampus": {"name": "Taken over"},
    "updateCampus": {"name": "Taken over"},
    "updateUser": {"full_name": "Taken over"},
    "updateRole": {"name": "Taken over", "permissions": []},
    "resetUserMfa": {"reason": "taking over"},
    "onboardOrganization": onboarding("never-created"),
    "suspendOrganization": {"reason": "taking over"},
    "reactivateOrganization": {"reason": "taking over"},
    "suspendSchool": {"reason": "taking over"},
    "reactivateSchool": {"reason": "taking over"},
    "resetSoleAdministratorMfa": {"reason": "taking over"},
}


def all_operations(app):
    for path, item in app.openapi()["paths"].items():
        for method, op in item.items():
            yield op["operationId"], method.upper(), path.removeprefix("/api/v1")


@pytest.fixture
def pair(world):
    a, b = world.org(), world.org()
    return a, b, a.person("organization_administrator"), b.person("organization_administrator")


def test_every_operation(app, world, pair):
    a, b, attacker, _ = pair
    victim = b.person("teacher", 0, name="Private Victim")
    assignment = victim.browser.get("/me").json()["assignments"][0]["id"]
    theirs = b.academics()
    record = b.transport(
        b.comm(b.hr(b.admissions(b.portal(b.exams(b.fees(b.attendance(b.student(theirs))))))))
    )
    b.library(record)
    mine = a.academics()
    own = a.comm(a.admissions(a.portal(a.exams(a.fees(a.student(mine, "Own Child"))))))
    foreign = {
        **academic_ids(theirs),
        **record.ids,
        "on": theirs.first,
        "organization_id": b.id,
        "school_id": b.schools[0].id,
        "campus_id": b.schools[0].campuses[0],
        "user_id": victim.id,
        "role_id": b.custom_role("school.view"),
        "assignment_id": assignment,
        "session_id": uuid7(),
        "way": "sms",
        "event": "absence",
    }
    missing = {name: uuid7() for name in foreign} | {"on": theirs.first, "month": "2027-01"}
    bodies = {
        **BODIES,
        **academic_bodies(mine, attacker),
        **student_bodies(own),
        **attendance_bodies(own),
        **fee_bodies(own),
        **exam_bodies(own),
        **portal_bodies(own),
        **admission_bodies(own),
        **hr_bodies(own),
        **comm_bodies(own),
        **transport_bodies(own),
        **library_bodies(own),
        "assignRole": {"role_id": str(a.role("teacher")), "scope_type": "organization"},
    }
    forms = student_files(own) | admission_files() | hr_files() | comm_files() | transport_files()
    before = state(b)
    report = {}
    for operation, method, path in all_operations(app):
        if operation in LISTS:
            answer = attacker.browser.request(method, path)
            assert "Private Victim" not in answer.text and str(b.id) not in answer.text
            assert b.slug not in answer.text and str(b.schools[0].id) not in answer.text
            report[operation] = "own data only"
            continue
        if operation in SEARCHES:
            answer = attacker.browser.request(method, path, json=SEARCHES[operation])
            assert answer.status_code == 200, (operation, answer.text)
            assert b"Private" not in answer.content and str(record.student) not in answer.text
            report[operation] = "own data only"
            continue
        if operation in PAYMENTS:
            body = bodies[operation]
            wanted = {**body["payments"][0], "student_id": str(record.student)}
            sent = {**body, "payments": [wanted]}
            answer = attacker.browser.post(path, json=sent, headers=KEY)
            assert answer.status_code == 404, answer.text
            report[operation] = "404, same as missing"
            continue
        if operation == "startTeacherThread":
            answer = attacker.browser.post(path, json=comm_bodies(record)[operation])
            assert answer.status_code == 404, answer.text
            report[operation] = "404, same as missing"
            continue
        if operation == "openTrip":
            answer = attacker.browser.post(path, json=transport_bodies(record)[operation])
            assert answer.status_code == 404, answer.text
            report[operation] = "404, same as missing"
            continue
        if operation == "createPortalLetters":
            for school in (a, b):
                sent = {
                    "guardian_ids": [str(record.guardian)],
                    "school_id": str(school.schools[0].id),
                }
                answer = attacker.browser.post(path, json=sent)
                assert answer.status_code == 404, answer.text
            report[operation] = "404, same as missing"
            continue
        if operation in (
            "getMyReceipt",
            "getApplicantPayment",
        ):  # a family's session only, which staff do not have
            answer = attacker.browser.get(path.format(**foreign))
            assert answer.status_code == 401, answer.text
            report[operation] = "refused"
            continue
        if operation in OWN_ONLY or operation in FOREIGN_TOKENS:
            assert "{" not in path, f"{operation} takes an identifier and needs a real case"
            report[operation] = "no identifier"
            continue
        if "{" not in path and not path.startswith("/platform") and operation != "createUser":
            pytest.fail(f"{operation} has no isolation case")
        if operation == "createUser":
            body = {
                "full_name": "x",
                "username": "x.y.z",
                "assignments": [b.scope_json(a.role("teacher"), 0)],
            }
            answer = attacker.browser.post(path, json=body)
            assert answer.status_code == 422, answer.text
            report[operation] = "refused"
            continue
        json = bodies.get(operation)
        if path.startswith("/teacher-assignments"):
            foreign["assignment_id"] = theirs.assignment_id
        if path.startswith("/applicant-documents"):
            foreign["document_id"] = record.ids["applicant_document_id"]
        sent = forms.get(operation) or {"json": json}
        wanted = attendance_query(operation, theirs) or exam_query(operation, record.ids)
        wanted = wanted or transport_query(operation, theirs.year_id)
        wanted = wanted or library_query(operation, theirs.first)
        real = attacker.browser.request(
            method, path.format(**foreign | hr_ids(path, record)) + wanted, headers=KEY, **sent
        )
        invented = attacker.browser.request(
            method, path.format(**missing) + wanted, headers=KEY, **sent
        )
        if operation == "returnFromProvider":  # leads to the start page, whatever the number is
            places = [(r.status_code, r.headers["location"], r.text) for r in (real, invented)]
            assert places == [(303, "/", "")] * 2
            report[operation] = "303, same as missing"
            continue
        assert real.status_code in (403, 404), (operation, real.status_code, real.text)
        same = lambda r: (r.status_code, {**r.json(), "request_id": ""})  # noqa: E731
        assert same(real) == same(invented), operation
        report[operation] = f"{real.status_code}, same as missing"
    assert state(b) == before
    assert len(report) == len(list(all_operations(app))) >= 60
    print("\n".join(f"{name:32} {result}" for name, result in sorted(report.items())))


def state(org):
    """Everything stored for an organization, except routine session activity."""
    from sqlalchemy import text

    from erp.core.tenancy import tenant_transaction

    with tenant_transaction(org.id) as db:
        return {
            # Sorted here: the first two columns do not always fix an order.
            table: sorted(str(r) for r in db.execute(text(f"SELECT * FROM {table}")))
            for table in (
                "organizations",
                "schools",
                "campuses",
                "users",
                "roles",
                "role_assignments",
                *ACADEMIC_TABLES,
                *STUDENT_TABLES,
                *ATTENDANCE_TABLES,
                *FEE_TABLES,
                *EXAM_TABLES,
                *PORTAL_TABLES,
                *PAYMENT_TABLES,
                *ADMISSION_TABLES,
                *HR_TABLES,
                *COMM_TABLES,
                *TRANSPORT_TABLES,
                *LIBRARY_TABLES,
            )
        }


def test_a_guardian_reaches_only_what_is_made_for_guardians(app, world):
    """Everything of staff refuses a guardian, also about the guardian's own child (FR-005)."""
    org = world.org()
    child = org.comm(
        org.hr(
            org.admissions(
                org.portal(org.exams(org.fees(org.attendance(org.student(org.academics())))))
            )
        )
    )
    org.transport(child)
    org.library(child)
    family = org.guardian(child, link=True)
    ids = {
        **academic_ids(child.setup),
        **child.ids,
        "on": child.setup.first,
        "assignment_id": child.setup.assignment_id,
        "organization_id": org.id,
        "user_id": family.id,
        "role_id": org.role("teacher"),
        "session_id": uuid7(),
        "way": "sms",
        "event": "absence",
    }
    bodies = {**BODIES, **student_bodies(child), **fee_bodies(child), **portal_bodies(child)}
    bodies |= admission_bodies(child) | hr_bodies(child) | comm_bodies(child)
    bodies |= transport_bodies(child) | library_bodies(child)
    before, checked = state(org), 0
    for path, item in app.openapi()["paths"].items():
        for method, op in item.items():
            if op["x-permission"] in OPEN_ACCESS:
                continue
            url = path.removeprefix("/api/v1").format(**ids | hr_ids(path, child))
            files = student_files(child) | admission_files() | hr_files() | comm_files()
            files |= transport_files()
            sent = files.get(op["operationId"]) or {"json": bodies.get(op["operationId"])}
            answer = family.browser.request(method.upper(), url, headers=KEY, **sent)
            assert answer.status_code in (403, 404), (op["operationId"], answer.text)
            assert "Private" not in answer.text
            checked += 1
    assert state(org) == before
    assert checked > 150


def test_a_guardian_reaches_only_own_children(app, world):
    """Another child of the same class, and one of another customer, look like an invented one."""
    a, b = world.org(), world.org()
    setup = a.academics()
    own, other = (
        a.comm(a.exams(a.fees(a.student(setup, f"Private {n}")))) for n in ("Own", "Other")
    )
    theirs = b.comm(b.portal(b.exams(b.fees(b.student(b.academics())))))
    a.portal(other)
    a.library(other)
    b.library(theirs)
    family, before = a.guardian(own), (state(a), state(b))
    bodies = portal_bodies(own) | comm_bodies(own) | library_bodies(own)
    missing = {name: uuid7() for name in theirs.ids}
    checked = 0
    for path, item in app.openapi()["paths"].items():
        for method, op in item.items():
            if op["x-permission"] != "guardian" or "{" not in path:
                continue
            answers = []
            for ids in (other.ids, theirs.ids, missing):
                url = path.removeprefix("/api/v1").format(**ids)
                body = bodies.get(op["operationId"])
                answer = family.browser.request(method.upper(), url, json=body, headers=KEY)
                answers.append({**answer.json(), "request_id": "", "status": answer.status_code})
            assert answers[0]["status"] == 404, op["operationId"]
            assert answers[0] == answers[1] == answers[2], op["operationId"]
            # The own child with something that belongs to another child.
            if path.count("{") > 1:
                url = path.removeprefix("/api/v1").format(
                    **{**other.ids, "student_id": own.student}
                )
                answer = family.browser.request(method.upper(), url, json=body, headers=KEY)
                assert answer.status_code == 404, op["operationId"]
            checked += 1
    assert (state(a), state(b)) == before
    print(checked, "operations for guardians")


def test_foreign_ids_inside_requests(pair):
    a, b, attacker, _ = pair
    mine = a.person("teacher", 0)
    url = f"/users/{mine.id}/assignments"
    wrong_school = b.scope_json(a.role("teacher"), 0)
    wrong_role = a.scope_json(b.role("teacher"), 0)
    for body in (wrong_school, wrong_role):
        assert attacker.browser.post(url, json=body).status_code == 422
    mixed = {**a.scope_json(a.role("teacher"), 0, 0), "campus_id": str(b.schools[0].campuses[0])}
    assert attacker.browser.post(url, json=mixed).status_code == 422
    listed = attacker.browser.get("/users", params={"school_id": str(b.schools[0].id)})
    assert listed.json()["items"] == []
    events = attacker.browser.get("/audit-events", params={"target_id": str(b.id)})
    assert events.json()["items"] == []


def test_foreign_tokens(world, pair):
    a, b, _, _ = pair
    victim = b.person("teacher", 0)
    b.browser().post("/auth/password/forgot", json={"identifier": victim.username})
    world.work()
    token = world.mailbox.last("password_reset", victim.email).token
    elsewhere = a.browser()
    body = {"token": token, "new_password": NEW_PASSWORD}
    assert elsewhere.post("/auth/password/reset", json=body).status_code == 400
    assert elsewhere.post("/auth/invitations/accept", json=body).status_code == 400
    assert elsewhere.post("/auth/email/verify", json={"token": token}).status_code == 400
    assert elsewhere.post("/auth/google/complete", json={"code": token}).status_code == 400
    credentials = {"identifier": victim.username, "password": PASSWORD}
    assert elsewhere.post("/auth/sign-in", json=credentials).status_code == 401
    assert b.browser().post("/auth/password/reset", json=body).status_code == 204
