"""Story 2: leave that staff ask for and another person decides."""

from datetime import timedelta

from erp.core import clock
from tests.integration.test_hr_records import add, details, turn_on


def monday():
    """A Monday some weeks ahead, so that none of the days has passed."""
    day = clock.now().date() + timedelta(days=21)
    return day - timedelta(days=day.weekday())


def school(world, *, days: int = 12, paid: bool = True, **type_):
    org = world.org()
    teacher = org.person("teacher", 0, name="Anita Teacher")
    admin, base = turn_on(org)
    staff = add(
        admin, base, details(org, user_id=str(teacher.id), teaching=True, joined_on="2020-06-01")
    )
    kind = admin.put(
        f"{base}/leave-types",
        json={
            "version": 0, "name": "Casual", "days_per_year": days, "carry_over": 0,
            "half_days": True, "paid": paid, "active": True, **type_,
        },
    )  # fmt: skip
    assert kind.status_code == 200, kind.text
    return org, admin, base, teacher.browser, staff, kind.json()["id"]


def ask(teacher, kind, first, last=None, status: int = 200, **more):
    body = {"type_id": kind, "first_day": str(first), "last_day": str(last or first), **more}
    made = teacher.post("/me/staff/leave", json=body)
    assert made.status_code == status, made.text
    return made.json()


def decide(admin, request, decision="approve", status: int = 200, **more):
    body = {"version": request["version"], "decision": decision, **more}
    made = admin.post(f"/hr/leaves/{request['id']}", json=body)
    assert made.status_code == status, made.text
    return made.json()


def remaining(teacher) -> int:
    return teacher.get("/me/staff/balances").json()["items"][0]["remaining"]


def test_twelve_days_less_two_approved_leaves_ten(world):
    _, admin, _, teacher, _, kind = school(world)
    asked = ask(teacher, kind, monday(), monday() + timedelta(days=1))
    assert (asked["days"], asked["status"], remaining(teacher)) == (200, "waiting", 1200)
    approved = decide(admin, asked)
    assert (approved["status"], approved["unpaid_days"], remaining(teacher)) == (
        "approved",
        0,
        1000,
    )


def test_days_off_are_not_counted_and_half_days_are_possible(world):
    _, _, _, teacher, _, kind = school(world)
    sunday = monday() + timedelta(days=6)
    body = {"type_id": kind, "first_day": str(monday()), "last_day": str(sunday)}
    counted = teacher.post("/me/staff/leave/count", json=body).json()
    assert counted == {"days": 600, "unpaid_days": 0, "remaining": 1200}
    assert ask(teacher, kind, sunday, status=422)["fields"] == {"first_day": "no_working_day"}
    assert ask(teacher, kind, monday(), half=True)["days"] == 50


def test_days_beyond_the_balance_are_without_pay_and_the_approver_is_told(world):
    _, admin, base, teacher, _, kind = school(world, days=2)
    asked = ask(teacher, kind, monday(), monday() + timedelta(days=3))
    [waiting] = admin.get(f"{base}/leaves?status=waiting").json()["items"]
    assert waiting["unpaid_days"] == 200
    approved = decide(admin, asked)
    assert (approved["unpaid_days"], remaining(teacher)) == (200, 0)
    cancelled = decide(admin, approved, "cancel")
    assert (cancelled["status"], remaining(teacher)) == ("cancelled", 200)


def test_a_refusal_needs_a_reason_and_changes_no_balance(world):
    _, admin, _, teacher, _, kind = school(world)
    asked = ask(teacher, kind, monday())
    assert decide(admin, asked, "refuse", 422)["fields"] == {"note": "required"}
    decide(admin, asked, "refuse", note="Examination week.")
    [mine] = teacher.get("/me/staff/leave").json()["items"]
    assert (mine["status"], mine["note"]) == ("refused", "Examination week.")
    assert remaining(teacher) == 1200


def test_no_two_requests_for_the_same_day_and_one_can_be_withdrawn(world):
    _, _, _, teacher, _, kind = school(world)
    first = ask(teacher, kind, monday(), monday() + timedelta(days=2))
    assert ask(teacher, kind, monday() + timedelta(days=2), status=409)["code"] == "leave_overlaps"
    path = f"/me/staff/leave/{first['id']}/withdraw"
    assert teacher.post(path, json={"version": first["version"]}).json()["status"] == "withdrawn"
    ask(teacher, kind, monday())


def test_nobody_decides_their_own_leave_or_balance(world):
    org, admin, base, _, _, kind = school(world)
    office = org.person("school_administrator", 0, name="Office Head")
    own = add(admin, base, details(org, user_id=str(office.id), full_name="x"))
    asked = ask(office.browser, kind, monday())
    assert decide(office.browser, asked, status=409)["code"] == "own_request"
    change = {"type_id": kind, "days": 500, "reason": "more for me"}
    refused = office.browser.post(f"/hr/staff/{own['id']}/balances", json=change)
    assert (refused.status_code, refused.json()["code"]) == (409, "own_request")


def test_who_is_away_on_a_day_and_an_adjustment(world):
    _, admin, base, teacher, staff, kind = school(world)
    decide(admin, ask(teacher, kind, monday()))
    [away] = admin.get(f"{base}/leaves?on={monday()}").json()["items"]
    assert (away["full_name"], away["classes"]) == ("Anita Teacher", [])
    assert admin.get(f"{base}/leaves?on={monday() + timedelta(days=1)}").json()["items"] == []
    change = {"type_id": kind, "days": 150, "reason": "worked on a holiday"}
    made = admin.post(f"/hr/staff/{staff['id']}/balances", json=change)
    assert made.json()["items"][0]["remaining"] == 1250


def test_unpaid_leave_takes_nothing_from_a_balance(world):
    _, admin, _, teacher, _, kind = school(world, paid=False, days=0)
    approved = decide(admin, ask(teacher, kind, monday()))
    assert approved["unpaid_days"] == 100
