"""Story 3: who was at work, corrections, and closing a month."""

from datetime import timedelta

from erp.core import clock
from tests.integration.test_hr_records import actions, add, details, turn_on


def last_month():
    """The first day of the month before this one."""
    first = clock.now().date().replace(day=1)
    return (first - timedelta(days=1)).replace(day=1)


def a_weekday(n: int = 0):
    day = last_month() + timedelta(days=7)
    day -= timedelta(days=day.weekday())
    return day + timedelta(days=n)


def school(world):
    org = world.org()
    admin, base = turn_on(org)
    staff = add(admin, base, details(org))
    return org, admin, base, staff


def mark(admin, base, on, staff, status="present", version=0, expect=200, **more):
    body = {"entries": [{"staff_id": staff["id"], "status": status, "version": version}], **more}
    made = admin.put(f"{base}/days/{on}", json=body)
    assert made.status_code == expect, made.text
    return made.json()


def test_a_correction_needs_a_reason_and_keeps_the_earlier_entry(world):
    org, admin, base, staff = school(world)
    [line] = mark(admin, base, a_weekday(), staff)["items"]
    assert (line["status"], line["version"], line["day_off"]) == ("present", 1, False)
    assert mark(admin, base, a_weekday(), staff, "late", 1, 422)["fields"] == {"reason": "required"}
    [line] = mark(admin, base, a_weekday(), staff, "late", 1, reason="Came at ten.")["items"]
    assert (line["status"], line["version"]) == ("late", 2)
    assert "hr_day.recorded" in actions(org)
    assert mark(admin, base, a_weekday(), staff, "absent", 1, 409)["code"] == "changed"


def test_a_month_lists_missing_days_and_then_changes_need_a_second_person(world):
    org, admin, base, staff = school(world)
    mark(admin, base, a_weekday(), staff, "absent")
    mark(admin, base, a_weekday(1), staff, "half")
    month = f"{last_month():%Y-%m}"
    [line] = admin.get(f"{base}/months/{month}").json()["items"]
    assert (line["absent"], line["half"], line["unpaid"]) == (1, 1, 150)
    assert line["missing"] > 10
    refused = admin.post(f"{base}/months/{month}", json={})
    assert refused.json()["code"] == "days_missing"
    closed = admin.post(f"{base}/months/{month}", json={"confirm_missing": True})
    assert closed.status_code == 200, closed.text
    assert closed.json()["closed"] is True
    assert mark(admin, base, a_weekday(2), staff, expect=409)["code"] == "month_closed"
    ask = {"on": str(a_weekday()), "status": "present", "reason": "Was on duty outside."}
    asked = admin.post(f"/hr/staff/{staff['id']}/day-changes", json=ask)
    assert asked.status_code == 200, asked.text
    path = f"/hr/day-changes/{asked.json()['id']}"
    assert admin.post(path, json={"approve": True}).json()["code"] == "own_request"
    other = org.person("principal", 0).browser
    assert other.post(path, json={"approve": True}).json()["approved"] is True
    [line] = admin.get(f"{base}/months/{month}").json()["items"]
    assert (line["absent"], line["present"], line["unpaid"]) == (0, 1, 50)


def test_a_day_to_come_cannot_be_recorded(world):
    _, admin, base, staff = school(world)
    tomorrow = clock.now().date() + timedelta(days=2)
    assert mark(admin, base, tomorrow, staff, expect=422)["code"] == "invalid"


def test_people_see_only_their_own_month(world):
    org, admin, base, _ = school(world)
    teacher = org.person("teacher", 0)
    add(admin, base, details(org, user_id=str(teacher.id), born_on="1990-01-01", teaching=True))
    [line] = teacher.browser.get(f"/me/staff/months/{last_month():%Y-%m}").json()["items"]
    assert line["full_name"] == "Asha Example"
    path = f"{base}/months/{last_month():%Y-%m}"
    assert teacher.browser.get(path).status_code in (403, 404)
