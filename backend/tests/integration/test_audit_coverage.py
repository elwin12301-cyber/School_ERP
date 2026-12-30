"""Story 8: every action named in FR-033 is recorded, at once (FR-034, SC-006)."""

import time as real_time

from erp.core import clock
from tests.academic_api import Setup, day
from tests.factories import NEW_PASSWORD, PASSWORD, code, onboarding
from tests.integration.test_academic_closed_years import changing
from tests.integration.test_google import FakeGoogle, journey

EXPECTED = {
    "session.sign_in",
    "session.sign_out",
    "session.blocked",
    "session.ended_all",
    "password.changed",
    "password.reset_requested",
    "password.reset",
    "password.admin_reset",
    "mfa.enabled",
    "mfa.disabled",
    "mfa.failed",
    "mfa.recovery_codes_replaced",
    "mfa.admin_reset",
    "google.linked",
    "google.unlinked",
    "invitation.requested",
    "invitation.accepted",
    "invitation.revoked",
    "user.created",
    "user.updated",
    "user.deactivated",
    "user.reactivated",
    "role.created",
    "role.updated",
    "assignment.created",
    "assignment.removed",
    "school.created",
    "school.updated",
    "campus.created",
    "campus.updated",
    "organization.created",
    "organization.updated",
    "organization.suspended",
    "organization.reactivated",
    "school.suspended",
    "school.reactivated",
    "access.denied",
    "isolation.address_mismatch",
}


def test_every_listed_action(app, world, monkeypatch):
    platform = world.platform_admin().browser
    slug = world.slug()
    created = platform.post("/platform/organizations", json=onboarding(slug)).json()
    org = world.org()
    org.id, org.slug = type(org.id)(created["id"]), slug
    org.schools = [type(org.schools[0])(type(org.id)(created["schools"][0]["id"]), [])]
    owner = org.person("organization_administrator").browser
    teacher = org.person("teacher", 0)
    leaver = org.person("teacher", 0)
    base = f"/users/{teacher.id}"

    bad = {"identifier": leaver.username, "password": "wrong"}
    for _ in range(5):
        org.browser().post("/auth/sign-in", json=bad)
    fake = FakeGoogle(monkeypatch)
    journey(app, fake, teacher.browser, "link")
    teacher.browser.delete("/me/google")
    secret = teacher.browser.post("/me/mfa/enrol").json()["secret"]
    teacher.browser.post("/me/mfa/confirm", json={"code": code(secret)})
    teacher.browser.post("/me/mfa/recovery-codes")
    teacher.browser.post("/me/reauthenticate", json={"password": PASSWORD, "code": "000000"})
    teacher.browser.delete("/me/mfa")
    teacher.browser.put("/me/password", json={"new_password": NEW_PASSWORD})
    teacher.browser.get("/users")
    org.browser().post("/auth/password/forgot", json={"identifier": teacher.username})
    world.work()
    token = world.mailbox.last("password_reset").token
    body = {"token": token, "new_password": PASSWORD}
    org.browser().post("/auth/password/reset", json=body)
    signed_in = org.browser()
    good = {"identifier": teacher.username, "password": PASSWORD}
    signed_in.post("/auth/sign-in", json=good)
    signed_in.post("/auth/sign-out")
    leaver.browser.delete("/me/sessions")

    owner.patch(base, json={"full_name": "Renamed"})
    owner.post(f"{base}/reset-access")
    owner.post(f"{base}/reset-mfa", json={"reason": "lost phone"})
    owner.post(f"{base}/deactivate")
    owner.post(f"{base}/reactivate")
    new = {
        "full_name": "N",
        "username": "new.one",
        "email": f"{slug}@example.com",
        "assignments": [org.scope_json(org.role("teacher"), 0)],
    }
    invited = owner.post("/users", json=new).json()["user"]
    owner.delete(f"/users/{invited['id']}/invitation")
    second = {**new, "username": "new.two", "email": f"two{slug}@example.com"}
    owner.post("/users", json=second)
    world.work()
    token = world.mailbox.last("invitation", second["email"]).token
    accept = {"token": token, "new_password": NEW_PASSWORD}
    org.browser().post("/auth/invitations/accept", json=accept)
    role = owner.post("/roles", json={"name": "R", "permissions": []}).json()
    owner.put(f"/roles/{role['id']}", json={"name": "R2", "permissions": []})
    given = owner.post(f"{base}/assignments", json=org.scope_json(org.role("librarian"), 0)).json()
    owner.delete(f"{base}/assignments/{given['id']}")
    owner.patch("/organization", json={"name": "Renamed"})
    school = owner.post("/schools", json={"name": "S2", "campus_name": "C"}).json()
    owner.patch(f"/schools/{school['id']}", json={"name": "S3"})
    owner.patch(f"/campuses/{school['campuses'][0]['id']}", json={"name": "C2"})
    copied = world.org().browser()
    copied.cookies.set("session", owner.cookies["session"])
    copied.get("/me")
    reason = {"reason": "testing"}
    url = f"/platform/organizations/{org.id}"
    for path in (f"{url}/schools/{school['id']}", url):
        platform.post(f"{path}/suspend", json=reason)
        started = real_time.monotonic()
        assert platform.post(f"{path}/reactivate", json=reason).status_code == 200
    events = org.events()
    assert real_time.monotonic() - started < 60
    assert EXPECTED - {e.action for e in events} == set()
    for event in events:
        assert event.organization_id == org.id and event.actor_label and event.result
        assert abs((clock.now() - event.occurred_at).total_seconds()) < 300
    for action in ("user.updated", "school.updated", "role.updated", "organization.updated"):
        event = next(e for e in events if e.action == action)
        assert event.old_values and event.new_values


# What each academic operation records. The test fails if a new operation is missing here.
ACADEMIC = {
    "createAcademicYear": "academic_year.created",
    "updateAcademicYear": "academic_year.updated",
    "deleteAcademicYear": "academic_year.deleted",
    "makeYearCurrent": "academic_year.made_current",
    "reopenAcademicYear": "academic_year.reopened",
    "closeAcademicYear": "academic_year.closed",
    "copyAcademicYear": "academic_year.copied",
    "createBoard": "board.created",
    "updateBoard": "board.updated",
    "deleteBoard": "board.deleted",
    "createClasses": "class.created",
    "updateClass": "class.updated",
    "orderClasses": "class.reordered",
    "deleteClass": "class.deleted",
    "createSubjects": "subject.created",
    "updateSubject": "subject.updated",
    "deleteSubject": "subject.deleted",
    "setClassSubjects": "class_subjects.updated",
    "copyClassSubjects": "class_subjects.updated",
    "createCombination": "combination.created",
    "updateCombination": "combination.updated",
    "deleteCombination": "combination.deleted",
    "createSections": "section.created",
    "updateSection": "section.updated",
    "deleteSection": "section.deleted",
    "assignTeacher": "teaching.assigned",
    "endTeacherAssignment": "teaching.ended",
    "deleteTeacherAssignment": "teaching.removed",
}


def test_every_academic_change_is_recorded_with_its_author(app, world):
    """FR-025, SC-006: each successful change adds an event at once."""
    assert set(ACADEMIC) == {operation for operation, _, _ in changing(app)}
    org = world.org()
    owner = Setup(org, org.person("organization_administrator", name="Omar Owner"))
    teacher = org.person("teacher", 0)
    done = set()

    def does(operation, method, path, json=None, status=200):
        before = len(org.events())
        answer = owner.call(method, path, json, status)
        new = org.events()[before:]
        assert ACADEMIC[operation] in {e.action for e in new}, operation
        for event in new:
            assert event.organization_id == org.id and event.result == "success"
            assert event.actor_user_id == owner.person.id and event.actor_label
            assert str(event.school_id) == str(owner.school_id)
            assert event.old_values or event.new_values, operation
        done.add(operation)
        return answer

    school = f"/schools/{owner.school_id}"
    dates = {"name": "One", "starts_on": day(-100), "ends_on": day(200)}
    year = does("createAcademicYear", "POST", f"{school}/academic-years", dates, 201)
    url = f"/academic-years/{year['id']}"
    does("updateAcademicYear", "PATCH", url, {"version": 1, "name": "First"})
    current = {"version": 2, "closes_year_id": None}
    does("makeYearCurrent", "POST", f"{url}/make-current", current)
    board = does("createBoard", "POST", f"{school}/boards", {"name": "B"}, 201)
    does("updateBoard", "PATCH", f"/boards/{board['id']}", {"version": 1, "name": "CBSE"})
    spare = does("createBoard", "POST", f"{school}/boards", {"name": "Spare"}, 201)
    does("deleteBoard", "DELETE", f"/boards/{spare['id']}", status=204)
    names = {"names": ["Class 8", "Class 9", "Class 10"]}
    eight, nine, ten = does("createClasses", "POST", f"{school}/classes", names, 201)
    order = {"class_ids": [c["id"] for c in (nine, eight, ten)]}
    does("orderClasses", "PUT", f"{school}/classes/order", order)
    renamed = {"version": eight["version"], "name": "Eight"}
    does("updateClass", "PATCH", f"/classes/{eight['id']}", renamed)
    does("deleteClass", "DELETE", f"/classes/{ten['id']}", status=204)
    subjects = {"subjects": [{"name": "Maths"}, {"name": "Art"}]}
    maths, art = does("createSubjects", "POST", f"{school}/subjects", subjects, 201)
    does("updateSubject", "PATCH", f"/subjects/{maths['id']}", {"version": 1, "name": "M"})
    does("deleteSubject", "DELETE", f"/subjects/{art['id']}", status=204)
    inside = f"{url}/classes/{eight['id']}"
    chosen = {
        "version": 0,
        "subjects": [{"subject_id": maths["id"], "requirement": "compulsory"}],
    }
    does("setClassSubjects", "PUT", f"{inside}/subjects", chosen)
    does("copyClassSubjects", "POST", f"{inside}/subjects/copy", {"class_ids": [nine["id"]]})
    taught = owner.get(inside)["subjects"][0]["id"]
    combination = {"name": "Science", "class_subject_ids": [taught]}
    made = does("createCombination", "POST", f"{inside}/combinations", combination, 201)
    path = f"/combinations/{made['id']}"
    does("updateCombination", "PATCH", path, {"version": 1, "name": "Arts"})
    does("deleteCombination", "DELETE", path, status=204)
    sections = {
        "class_id": eight["id"],
        "campus_id": str(owner.campuses[0]),
        "sections": [{"name": "A"}, {"name": "B"}],
    }
    a, b = does("createSections", "POST", f"{url}/sections", sections, 201)
    does("updateSection", "PATCH", f"/sections/{a['id']}", {"version": 1, "room": "7"})
    does("deleteSection", "DELETE", f"/sections/{b['id']}", status=204)
    person = {"user_id": str(teacher.id), "starts_on": day(-10)}
    work = does("assignTeacher", "POST", f"/sections/{a['id']}/teachers", person, 201)
    ending = f"/teacher-assignments/{work['id']}/end"
    does("endTeacherAssignment", "POST", ending, {"last_day": day(-1)})
    coming = {**person, "starts_on": day(5)}
    work = does("assignTeacher", "POST", f"/sections/{a['id']}/teachers", coming, 201)
    does("deleteTeacherAssignment", "DELETE", f"/teacher-assignments/{work['id']}", status=204)
    following = {"name": "Two", "starts_on": day(300), "ends_on": day(600)}
    copied = does("copyAcademicYear", "POST", f"{url}/copy", {**following, "include": []})
    second = copied["year"]
    body = {"version": second["version"], "closes_year_id": year["id"]}
    does("makeYearCurrent", "POST", f"/academic-years/{second['id']}/make-current", body)
    does("reopenAcademicYear", "POST", f"{url}/reopen", {"reason": "A correction"})
    does("closeAcademicYear", "POST", f"{url}/close")
    extra = {"name": "Three", "starts_on": day(700), "ends_on": day(900)}
    third = does("createAcademicYear", "POST", f"{school}/academic-years", extra, 201)
    does("deleteAcademicYear", "DELETE", f"/academic-years/{third['id']}", status=204)
    assert done == set(ACADEMIC)
