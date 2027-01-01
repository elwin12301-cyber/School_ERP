"""Every operation leaves an event, hides marks and stops at closed places (FR-031, FR-032)."""

import re

from sqlalchemy import text

from erp.core.tenancy import tenant_transaction
from erp.modules.exams import routes_marks, routes_results, routes_setup
from tests.exam_api import Exams, day
from tests.factories import KEY, exam_bodies
from tests.isolation.test_all_operations import all_operations


def exam_operations(app):
    """Everything in the exams package that changes something, and the download."""
    routers = (routes_setup.router, routes_marks.router, routes_results.router)
    own = {route.operation_id for router in routers for route in router.routes}
    own -= {"saveResultRelease"}  # with the other operations of feature 007: test_portal_privacy
    for name, method, path in all_operations(app):
        if name in own and (method != "GET" or name == "downloadResultSheet"):
            yield name, method, path


class Watch:
    """Notes which operations succeeded, and that each left an event of this person."""

    def __init__(self, app, org):
        self.org, self.seen = org, set()
        self.known = [
            (name, method, re.compile(re.sub(r"\{\w+\}", "[^/]+", path) + "$"))
            for name, method, path in exam_operations(app)
        ]

    def person(self, person):
        send = person.browser.request

        def request(method, url, **more):
            before = len(self.org.events())
            answer = send(method, url, **more)
            path = re.sub(r"^.*/api/v1", "", answer.request.url.path)
            for name, known, pattern in self.known:
                if known == method and pattern.search(path) and answer.status_code < 300:
                    new = self.org.events()[before:]
                    mine = [e for e in new if e.actor_user_id == person.person.id and e.school_id]
                    assert mine or "preview" in str(more.get("json")), name
                    self.seen.add(name)
            return answer

        person.browser.request = request
        return person


def test_every_change_and_download_leaves_an_event(app, world):
    org = world.org()
    watch = Watch(app, org)
    admin = watch.person(Exams(org, org.person("school_administrator", 0)))
    admin.ready_for_exams("Anu A", "Bala B")
    principal = watch.person(admin.as_person(org.person("principal", 0)))
    url = f"/schools/{admin.school_id}/exam-settings"
    admin.call("PATCH", url, {"version": 0, "ranks": True})
    spare = admin.grading("Spare", [("P", 0)])
    admin.call("PATCH", f"/grading-scales/{spare['id']}", {"version": 1, "name": "Spare two"})
    area = f"/co-scholastic-areas/{admin.area['id']}"
    admin.call("PATCH", area, {"version": 1, "name": "Conduct"})
    extra = admin.exam("Unit test", 10, 12)
    admin.call("PATCH", f"/exams/{extra['id']}", {"version": 1, "name": "Unit test one"})
    admin.call("DELETE", f"/exams/{extra['id']}", status=204)
    (ninth,) = admin.classes("Class 9")
    subjects = admin.get(f"/schools/{admin.school_id}/subjects")
    admin.teach(admin.year_, ninth, *subjects)
    copy = {"to_year_id": admin.year_["id"], "to_class_ids": [ninth["id"]]}
    admin.call("POST", f"{admin.plan_url}/copy", copy)
    paper = {
        "class_subject_id": admin.subject["Maths"],
        "on": day(-25),
        "starts_at": "09:00",
        "ends_at": "10:00",
    }
    timetable = f"/exams/{admin.half['id']}/timetable/{admin.item['id']}"
    admin.call("PUT", timetable, {"version": 0, "papers": [paper]})
    late = admin.add("Late L", joined_on=day(-3), section_id=admin.a["id"])
    admin.kids["Late L"] = late
    listed = {"student_id": late["id"], "section_id": admin.a["id"], "reason": "Was ill"}
    admin.call("POST", f"/exams/{admin.half['id']}/extra-students", listed, 204)
    everyone = {"Anu A": (61, 15), "Bala B": (50, 15), "Late L": (40, 10)}
    admin.fill(Maths=everyone, Science={"Anu A": 73, "Bala B": 60, "Late L": 44})
    body = {"version": admin.sheet()["version"], "note": "Look again"}
    principal.call("POST", f"{admin.url()}/return", body)
    admin.submit("Maths")
    student = {"student_id": admin.id("Anu A"), "version": 0, "remark": "A private remark"}
    given = {"kind": "exam", "period_id": admin.half["id"], "students": [student]}
    admin.call("PUT", f"/sections/{admin.a['id']}/assessments", given)
    principal.publish()
    file = f"/sections/{admin.a['id']}/results/file{admin.period()}"
    assert principal.browser.get(file).status_code == 200
    card = principal.cards()["Anu A"]
    asked = admin.correct(card, kind="remark", remark="Another private remark")
    admin.call("POST", f"/result-corrections/{asked['id']}/withdraw")
    asked = admin.correct(card, kind="remark", remark="Another private remark")
    principal.decide(asked)
    assert len(watch.seen) >= 20
    assert watch.seen == {name for name, _, _ in exam_operations(app)}

    # Somebody who reads the history without seeing results learns no mark and no remark.
    role = org.custom_role("audit.view")
    reader = org.person(role, 0).browser
    shown = reader.get("/audit-events?limit=100").text
    assert "result.correction_asked" in shown and "private remark" not in shown
    assert "private remark" in admin.browser.get("/audit-events?limit=100").text


def test_a_suspended_school_changes_nothing(app, world):
    org = world.org()
    child = org.exams(org.student(org.academics()))
    owner = org.person("organization_administrator")
    platform = world.platform_admin().browser
    place = f"/platform/organizations/{org.id}/schools/{child.setup.school_id}/suspend"
    assert platform.post(place, json={"reason": "unpaid"}).status_code < 300
    bodies, before = exam_bodies(child), len(org.events())
    ids = {**child.ids, "school_id": child.setup.school_id, "campus_id": child.setup.campus_id}
    ids |= {"year_id": child.setup.year_id, "class_id": child.setup.class_id}
    ids |= {"section_id": child.setup.section_id}
    checked = 0
    for operation, method, path in all_operations(app):
        if operation in {n for n, _, _ in exam_operations(app)} - {"downloadResultSheet"}:
            address, body = path.format(**ids), bodies.get(operation)
            answer = owner.browser.request(method, address, json=body, headers=KEY)
            assert answer.status_code == 409, (operation, answer.text)
            assert answer.json()["code"] == "school_suspended", operation
            checked += 1
    assert checked >= 20 and len(org.events()) == before


def test_a_closed_year_takes_only_corrections(world):
    org = world.org()
    admin = Exams(org, org.person("school_administrator", 0)).ready_for_exams("Anu A", "Bala B")
    principal = admin.as_person(org.person("principal", 0))
    admin.fill(Maths={"Anu A": (60, 15), "Bala B": (50, 15)}, Science={"Anu A": 7, "Bala B": 60})
    principal.publish()
    with tenant_transaction(org.id) as db:
        year = {"id": admin.year_["id"]}
        db.execute(text("UPDATE academic_years SET status = 'closed' WHERE id = :id"), year)
    assert (
        admin.enter("Maths", {"Anu A": (1, 1)}, admin.annual, status=409)["code"] == "year_closed"
    )
    assert admin.exam("New", 10, 12, status=409)["code"] == "year_closed"
    plan = admin.current_plan()
    admin.refused("PUT", admin.plan_url, plan, 409, "year_closed")
    card = principal.cards()["Anu A"]
    science = next(s for s in card["content"]["subjects"] if s["name"] == "Science")
    part = science["exams"][0]["parts"][0]["part_id"]
    asked = admin.correct(card, kind="mark", part_id=part, state="mark", value=7000)
    principal.decide(asked, status=403)  # only someone who may open the year again
    owner = admin.as_person(org.person("organization_administrator"))
    assert owner.decide(asked)["status"] == "approved"
    assert owner.cards()["Anu A"]["revision"] == 2
