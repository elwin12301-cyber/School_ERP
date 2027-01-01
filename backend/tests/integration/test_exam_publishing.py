"""Story 3: progress, preview and publishing (FR-013 to FR-018, R6, R7). Worked out by hand."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from tests.exam_api import Exams, day


@pytest.fixture
def admin(world):
    org = world.org()
    person = Exams(org, org.person("school_administrator", 0))
    return person.ready_for_exams("Anu A", "Bala B", "Chitra C")


@pytest.fixture
def principal(admin):
    return admin.as_person(admin.org.person("principal", 0))


def results(found):
    return {
        s["content"]["full_name"]: (
            s["content"]["percent"],
            s["content"]["grade"],
            s["content"]["passed"],
        )
        for s in found["students"]
    }


def test_progress_shows_who_is_late(admin, principal):
    admin.teacher("Maths")
    admin.enter("Maths", {"Anu A": (60, 15)})
    url = f"/campuses/{admin.a['campus_id']}/exam-progress?exam_id={admin.half['id']}"
    found = principal.get(url)
    rows = {
        (s["section_name"], s["subject_name"]): (s["status"], s["entered"], s["students"])
        for s in found["sheets"]
    }
    assert rows[("A", "Maths")] == ("in_progress", 1, 3)
    assert rows[("A", "Science")] == ("not_started", 0, 3)
    section = next(x for x in found["sections"] if x["section_name"] == "A")
    assert (section["submitted"], section["required"], section["published_at"]) == (0, 2, None)
    assert not [x for x in found["sections"] if x["section_name"] == "B"]  # nobody is there
    admin.teacher("Maths").get(url, 403)


def test_a_sheet_goes_back_with_a_note(admin, principal):
    maths = admin.teacher("Maths")
    maths.enter("Maths", {n: (40, 10) for n in admin.kids})
    sent = maths.submit("Maths")
    url = f"{admin.url()}/return"
    maths.call("POST", url, {"version": sent["version"], "note": "Check"}, 403)
    principal.call("POST", url, {"version": sent["version"], "note": ""}, 422)
    back = principal.call("POST", url, {"version": sent["version"], "note": "Check Anu"})
    assert back["summary"]["status"] == "in_progress" and back["summary"]["returned"]
    assert maths.sheet()["return_note"] == "Check Anu"
    principal.refused("POST", url, {"version": back["version"], "note": "Again"}, 409, "changed")
    maths.enter("Maths", {"Anu A": (41, 10)})
    assert maths.submit("Maths")["return_note"] is None
    actions = [h["action"] for h in maths.get(f"{maths.url()}/changes")]
    assert actions[:4] == ["submitted", "changed", "returned", "submitted"]


def test_figures_by_hand(admin, principal):
    admin.fill_half()
    found = principal.preview()
    assert found["missing"] == [] and found["required_missing"] == 0
    assert results(found) == {
        "Anu A": (79, "B1", True),  # 157 of 200 is 78.5
        "Bala B": (19, "E", False),  # 38 of 200
        "Chitra C": (50, "C", True),  # exempt from Maths, so 50 of 100
    }
    bala = next(s for s in found["students"] if s["content"]["full_name"] == "Bala B")
    maths = next(s for s in bala["content"]["subjects"] if s["name"] == "Maths")
    assert (maths["percent"], maths["passed"]) == (38, False)  # 20 is below the pass mark 26
    assert {"not_passed", "absent"} <= set(bala["notices"])
    chitra = next(s for s in found["students"] if s["content"]["full_name"] == "Chitra C")
    assert "exempt" in chitra["notices"]
    exempt = next(s for s in chitra["content"]["subjects"] if s["name"] == "Maths")
    assert (exempt["percent"], exempt["grade"], exempt["passed"]) == (None, None, None)


def test_the_year_uses_the_weights(admin, principal):
    admin.fill_half()
    admin.fill_annual()
    found = principal.preview(admin.year_, "year")
    assert results(found)["Anu A"] == (80, "B1", True)  # 85.2 and 74.8
    # Maths 38 and 52, Science 0 and 48: 46.4 and 28.8
    assert results(found)["Bala B"] == (38, "C", False)
    assert results(found)["Chitra C"] == (48, "C", True)  # Maths only 40; Science 20 + 36.6
    anu = next(s for s in found["students"] if s["content"]["full_name"] == "Anu A")
    maths = next(s for s in anu["content"]["subjects"] if s["name"] == "Maths")
    assert [(e["exam_name"], e["weight"]) for e in maths["exams"]] == [
        ("Half-yearly", 40),
        ("Annual", 60),
    ]
    term = {"id": admin.terms["First term"]}
    assert results(principal.preview(term, "term"))["Anu A"] == (79, "B1", True)


def test_publishing_what_was_seen(admin, principal):
    admin.enter("Maths", {"Anu A": (60, 15)})
    refused = principal.publish(status=409)
    assert refused["code"] == "sheets_missing"
    assert refused["fields"]["sheets"] == "Half-yearly: Maths, Half-yearly: Science"
    admin.enter("Maths", {"Bala B": (20, 18), "Chitra C": ("exempt", "exempt")})
    admin.submit("Maths")
    admin.fill(Science={"Anu A": 82, "Bala B": "absent", "Chitra C": 50})
    seen = principal.preview()["digest"]
    sheet = admin.sheet("Science")
    principal.call(
        "POST", f"{admin.url('Science')}/return", {"version": sheet["version"], "note": "Check"}
    )
    admin.enter("Science", {"Anu A": 83})
    admin.submit("Science")
    assert principal.publish(digest=seen, status=409)["code"] == "preview_changed"
    done = principal.publish()
    assert done["students"] == 3 and done["period_name"] == "Half-yearly"
    assert principal.cards()["Anu A"]["content"]["percent"] == 79
    assert principal.publish(digest=seen, status=409)["code"] == "already_published"
    (event,) = admin.org.events("result.published")
    assert event.new_values["students"] == 3 and "percent" not in str(event.new_values)


def test_published_results_do_not_change(admin, principal):
    admin.fill_half()
    principal.publish()
    version = admin.sheet()["version"]
    body = {"version": version, "note": "Again"}
    principal.refused("POST", f"{admin.url()}/return", body, 409, "result_published")
    plan = admin.current_plan()
    assert admin.get(admin.plan_url)["published"]
    admin.refused("PUT", admin.plan_url, {**plan, "pass_percent": 80}, 409, "result_published")
    bands = [{"grade": "X", "from_percent": 0, "description": None}]
    url = f"/grading-scales/{admin.scale['id']}"
    admin.refused("PATCH", url, {"version": 1, "bands": bands}, 409, "result_published")
    assert principal.cards()["Anu A"]["content"]["passed"]


def test_ten_people_publish_at_the_same_moment(admin, principal):
    admin.fill_half()
    other = admin.as_person(admin.org.person("principal", 0))
    digest = principal.preview()["digest"]
    body = {"kind": "exam", "period_id": admin.half["id"], "digest": digest}
    url = f"/sections/{admin.a['id']}/publications"

    def send(number):
        person = (principal, other)[number % 2]
        headers = {"Idempotency-Key": f"one-press-of-the-button-{number}"}
        answer = person.browser.post(url, json=body, headers=headers)
        return answer.status_code, answer.json().get("code")

    with ThreadPoolExecutor(10) as pool:
        found = list(pool.map(send, range(10)))
    assert found.count((201, None)) == 1 and found.count((409, "already_published")) == 9
    assert len(principal.cards()) == 3


def test_the_same_request_twice_publishes_once(admin, principal):
    admin.fill_half()
    digest = principal.preview()["digest"]
    first = principal.publish(digest=digest, key="same-key-for-both-calls")
    assert principal.publish(digest=digest, key="same-key-for-both-calls")["id"] == first["id"]
    assert len(admin.org.events("result.published")) == 1


def test_a_student_added_later_is_published_alone(admin, principal):
    admin.fill_half()
    principal.publish()
    late = admin.add("Late L", joined_on=day(-3), section_id=admin.a["id"])
    admin.kids["Late L"] = late
    extra = {"student_id": late["id"], "section_id": admin.a["id"], "reason": "Was ill"}
    admin.call("POST", f"/exams/{admin.half['id']}/extra-students", extra, 204)
    for subject, given in (("Maths", (50, 10)), ("Science", 40)):
        assert admin.enter(subject, {"Late L": given}, status=409)["code"] == "sheet_submitted"
        body = {"version": admin.sheet(subject)["version"], "note": "One more student"}
        principal.call("POST", f"{admin.url(subject)}/return", body)
        found = admin.enter(subject, {"Late L": given, "Anu A": 1})
        assert [p["code"] for p in found["problems"]] == ["published"]
        admin.submit(subject)
    found = principal.preview()
    assert results(found) == {"Late L": (50, "C", True)}
    assert principal.publish()["students"] == 1
    assert len(principal.cards()) == 4


def test_ranks_when_the_school_wants_them(admin, principal):
    url = f"/schools/{admin.school_id}/exam-settings"
    card = {**admin.get(url)["card"], "ranks": True}
    admin.call("PATCH", url, {"version": 0, "ranks": True, "card": card})
    admin.fill_half()
    principal.publish()
    cards = principal.cards()
    assert [cards[n]["content"]["rank"] for n in admin.kids] == [1, 3, 2]


def test_who_may_publish(admin):
    admin.fill_half()
    digest = admin.as_person(admin.org.person("principal", 0)).preview()["digest"]
    admin.publish(digest=digest, status=403)
    admin.teacher().publish(digest=digest, status=403)
    other = admin.as_person(admin.org.person("principal", 1))
    other.publish(digest=digest, status=404)
