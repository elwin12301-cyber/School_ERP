"""Story 5: access ends the day after the last day, and letters hold the recorded dates."""

from datetime import timedelta

from sqlalchemy import text

from erp.core import clock, jobs
from erp.core.tenancy import tenant_transaction
from tests.integration.test_hr_records import add, details, turn_on


def ok(answer):
    assert answer.status_code == 200, answer.text
    return answer.json()


def day(offset):
    return (clock.now().date() + timedelta(days=offset)).isoformat()


def run_jobs():
    while jobs.run_next():
        pass


def leave(browser, staff, left_on, status=200, **more):
    now = ok(browser.get(f"/hr/staff/{staff['id']}"))
    body = {"version": now["version"], "left_on": left_on, **more}
    made = browser.put(f"/hr/staff/{staff['id']}/leaving", json=body)
    assert made.status_code == status, made.text
    return made.json()


def teacher_record(world):
    org = world.org()
    admin, base = turn_on(org)
    teacher = org.person("teacher", 0, name="Anita Teacher")
    staff = add(
        admin,
        base,
        details(org, user_id=str(teacher.id), born_on="1990-01-01", teaching=True),
    )
    return org, admin, base, teacher, staff


def account(org, user_id):
    with tenant_transaction(org.id) as db:
        return db.execute(
            text(
                "SELECT status, (SELECT count(*) FROM role_assignments r WHERE r.user_id = u.id)"
                " FROM users u WHERE id = :id"
            ),
            {"id": user_id},
        ).one()


def test_access_ends_only_after_the_last_day(world):
    org, admin, _, teacher, staff = teacher_record(world)
    leave(admin, staff, day(5), reason="Moving away", hand_back="Laptop and keys")
    run_jobs()
    assert account(org, teacher.id) == ("active", 1)
    assert teacher.browser.get("/me/staff").status_code == 200
    open_ = ok(admin.get(f"/hr/staff/{staff['id']}/leaving"))
    assert open_["hand_back"] == "Laptop and keys"
    assert (
        admin.post(f"/hr/staff/{staff['id']}/letters", json={"kind": "experience"}).json()["code"]
        == "not_left"
    )

    leave(admin, staff, day(-1))
    run_jobs()
    assert account(org, teacher.id) == ("inactive", 0)
    assert teacher.browser.get("/me/staff").status_code == 401
    # The record and its history stay.
    assert ok(admin.get(f"/hr/staff/{staff['id']}"))["full_name"] == "Anita Teacher"


def test_a_day_taken_back_before_it_passes_ends_nothing(world):
    org, admin, _, teacher, staff = teacher_record(world)
    leave(admin, staff, day(3))
    leave(admin, staff, None)
    with tenant_transaction(org.id) as db:
        db.execute(text("UPDATE jobs SET run_after = now() WHERE kind = 'staff_leaving'"))
    run_jobs()
    assert account(org, teacher.id) == ("active", 1)


def test_letters_are_numbered_and_keep_the_text_as_issued(world):
    org, admin, base, _, staff = teacher_record(world)
    leave(admin, staff, day(-2))
    letters = f"/hr/staff/{staff['id']}/letters"
    first = ok(admin.post(letters, json={"kind": "experience"}))
    second = ok(admin.post(letters, json={"kind": "relieving"}))
    assert first["number"] != second["number"]
    now = ok(admin.get(f"/hr/staff/{staff['id']}"))
    change = {"version": now["version"], "designation": "Principal"}
    ok(admin.patch(f"/hr/staff/{staff['id']}", json=change))
    with tenant_transaction(org.id) as db:
        kept = db.execute(
            text("SELECT content->>'designation' FROM letters WHERE id = :id"), {"id": first["id"]}
        ).scalar_one()
    assert kept == staff["designation"]
    file = admin.get(f"/hr/letters/{first['id']}/file")
    assert file.status_code == 200 and file.content.startswith(b"%PDF")
    assert [x["number"] for x in ok(admin.get(letters))["items"]] == [
        first["number"],
        second["number"],
    ]

    # Someone who comes back is not entered a second time.
    again = details(org, full_name="Anita Teacher", born_on="1990-01-01")
    assert admin.post(f"{base}/staff", json=again).json()["code"] == "former_staff"


def test_nobody_ends_themselves_or_someone_who_reaches_further(world):
    org = world.org()
    admin, base = turn_on(org)
    boss = org.person("organization_administrator", name="Only Boss")
    theirs = add(admin, base, details(org, user_id=str(boss.id), born_on="1975-01-01"))
    leave(admin, theirs, day(-1), status=403)
    office = org.person("organization_administrator", name="Second Boss")
    own = add(office.browser, base, details(org, user_id=str(office.id), born_on="1985-01-01"))
    assert leave(office.browser, own, day(-1), status=409)["code"] == "own_request"
