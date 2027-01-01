"""Stories 1 and 8: giving guardians access (FR-001 to FR-006, FR-034)."""

import pytest
from sqlalchemy import text

from erp.core.tenancy import tenant_transaction
from tests.factories import NEW_PASSWORD, PASSWORD
from tests.portal_api import NOTICE, Family, Portal, day, guardian

CHECK = "/portal-letters/check"


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def admin(org):
    found = Portal(org, org.person("school_administrator", 0, name="Anita Admin"))
    _, _, found.a = found.ready("A")
    return found


def add(admin, name="Kavya Kumar", **extra):
    return admin.add(name, section_id=admin.a["id"], **extra)


def suspend(org, school_id):
    url = f"/platform/organizations/{org.id}/schools/{school_id}/suspend"
    answer = org.world.platform_admin().browser.post(url, json={"reason": "testing"})
    assert answer.status_code == 200, answer.text


def sign_in(org, username, password):
    body = {"identifier": username, "password": password}
    return org.browser().post("/auth/sign-in", json=body).status_code


def test_from_giving_access_to_the_first_visit(org, admin):
    child = add(admin)
    shown = admin.parent(child)
    assert shown["state"] == "no_access" and shown["version"] == 0 and not shown["username"]
    url = admin.url(shown)
    admin.refused("PUT", url, {"version": 0, "fees": True}, 409, "notice_missing")
    assert admin.notice()["number"] == 1
    given = admin.give(child)
    assert (given["state"], given["fees"], given["version"]) == ("waiting", True, 1)
    (letter,) = admin.letters(given)
    assert letter["children"] == ["Kavya"] and letter["username"].startswith("meena.")
    assert letter["address"] == f"http://{org.slug}.erp.test/letter"
    family = Family(org.browser())
    body = {"code": letter["code"].lower(), "phone_digits": "3210"}
    found = family.call("POST", CHECK, body)
    names = {"guardian_name": "Meena Kumar", "username": letter["username"]}
    assert found == {**names, "has_password": False}
    assert family.use(letter) == {"next": None}
    home = family.home()
    assert home["full_name"] == "Meena Kumar"
    assert [n["text"] for n in home["notices"]] == [NOTICE]
    assert admin.parent(child)["state"] == "active" and admin.parent(child)["last_sign_in"]
    # A letter works once, and its code is not kept in a readable form.
    family.call("POST", CHECK, body, 400)
    events = str(org.events()) + str(org.events("portal_letter.created"))
    assert letter["code"] not in events
    assert [e.actor_label for e in org.events("portal_letter.used")] == ["Meena Kumar"]
    assert sign_in(org, letter["username"], NEW_PASSWORD) == 200


def test_the_notice_comes_first_and_again_after_a_change(admin):
    admin.notice()
    child = add(admin)
    row = admin.give(child)
    (letter,) = admin.letters(row)
    family = Family(admin.org.browser())
    family.use(letter)
    path = f"/family/children/{child['id']}"
    assert family.get(path, 403)["code"] == "notice_unread"
    (notice,) = family.home()["notices"]
    wrong = {"school_id": notice["school_id"], "number": 2}
    family.call("POST", "/family/notice-readings", wrong, 422)
    family.read()
    family.get(path)
    assert family.home()["notices"] == []
    assert admin.notice(NOTICE, 1)["number"] == 1  # the same text is not a new version
    admin.refused(
        "PUT", f"/schools/{admin.school_id}/portal-notice", {"number": 0, "text": NOTICE * 2},
        409, "changed",
    )  # fmt: skip
    admin.notice(NOTICE * 2, 1)
    assert family.get(path, 403)["code"] == "notice_unread"
    assert [n["number"] for n in family.home()["notices"]] == [2]
    assert len(admin.org.events("portal_notice.shown")) == 1


def test_one_account_for_all_children_of_a_guardian(admin):
    admin.notice()
    first = add(admin)
    parent = admin.student(first)["contacts"]["guardians"][0]["guardian"]["id"]
    sister = add(admin, "Diya Kumar", guardians=[{"relationship": "mother", "guardian_id": parent}])
    one, two = admin.give(first), admin.give(sister, fees=False)
    assert one["username"] == two["username"]
    family = admin.family(first)
    assert family.names() == ["Diya Kumar", "Kavya Kumar"]
    assert [c["fees"] for c in family.home()["children"]] == [False, True]
    admin.end(admin.parent(first))
    assert family.names() == ["Diya Kumar"]  # still signed in, for the other child
    admin.end(admin.parent(sister))
    family.get("/family", 401)


def test_withdrawn_access_ends_at_once(org, admin):
    admin.notice()
    child, other = add(admin), add(admin, "Other Child")
    family = admin.family(child)
    path = f"/family/children/{child['id']}"
    family.get(path)
    family.get(f"/family/children/{other['id']}", 404)
    (denied,) = org.events("access.denied")
    assert str(denied.target_id) == other["id"]
    row = admin.parent(child)
    admin.refused("POST", f"{admin.url(row)}/end", {"version": 9}, 409, "changed")
    ended = admin.end(row)
    assert ended["state"] == "withdrawn"
    admin.end(ended, 409)
    family.get(path, 401)
    username = row["username"]
    assert sign_in(org, username, NEW_PASSWORD) == 200  # the account exists, and shows nothing
    again = Family(org.browser())
    again.browser.post("/auth/sign-in", json={"identifier": username, "password": NEW_PASSWORD})
    assert again.names() == []
    assert admin.give(child)["state"] == "active"
    assert again.names() == ["Kavya Kumar"]
    assert len(org.events("portal_access.ended")) == 1


def test_removing_the_guardian_or_leaving_ends_access(time, admin):
    admin.notice()
    father = guardian("Ravi Kumar", "98765 43210")
    child = add(admin, guardians=[guardian(), {**father, "relationship": "father"}])
    mother, father = admin.family(child, name="Meena Kumar"), admin.family(child, name="Ravi Kumar")
    links = admin.student(child)["contacts"]["guardians"]
    link = next(x for x in links if x["guardian"]["full_name"] == "Ravi Kumar")
    admin.call("DELETE", f"/guardian-links/{link['id']}", status=204)
    assert father.names() == [] and mother.names() == ["Kavya Kumar"]
    father.child(child, status=404)
    admission = admin.student(child)["admissions"][0]
    left = {"version": admission["version"], "last_day": day(-1), "reason": "moved_away"}
    admin.call("POST", f"/admissions/{admission['id']}/leaving", left)
    (shown,) = mother.home()["children"]
    assert shown["access_until"] == day(89)
    with tenant_transaction(admin.org.id) as db:
        db.execute(text("UPDATE admissions SET joined_on = joined_on - 200"))
        db.execute(text("DELETE FROM enrolments"))
        db.execute(text("UPDATE admissions SET last_day = last_day - 90"))
    assert mother.names() == []
    mother.child(child, status=404)
    assert admin.parent(child)["state"] == "ended"


def test_wrong_letters_all_look_the_same(org, admin):
    admin.notice()
    child = add(admin)
    row = admin.give(child)
    (old,) = admin.letters(row)
    (letter,) = admin.letters(row)
    visitor = Family(org.browser())
    assert visitor.use(old, status=400)["code"] == "invalid_letter"  # replaced by the newer one
    assert visitor.use({"code": "abcd-efgh-jkmn"}, status=400)["code"] == "invalid_letter"
    for _ in range(4):
        assert visitor.use(letter, digits="0000", status=400)["code"] == "invalid_letter"
    visitor.call("POST", CHECK, {"code": letter["code"], "phone_digits": "3210"})
    assert visitor.use(letter, digits="0000", status=400)["code"] == "invalid_letter"
    assert visitor.use(letter, status=400)["code"] == "invalid_letter"  # five wrong tries end it
    assert len(org.events("portal_letter.failed")) == 5
    (fresh,) = admin.letters(row)
    Family(org.browser()).use(fresh)


def test_a_letter_ends_after_seven_days_and_with_the_access(time, org, admin):
    admin.notice()
    child = add(admin)
    row = admin.give(child)
    (letter,) = admin.letters(row)
    row = admin.end(row)
    Family(org.browser()).use(letter, status=400)
    admin.refused(
        "POST", "/portal-letters",
        {"guardian_ids": [row["guardian_id"]], "school_id": str(admin.school_id)}, 404, "not_found",
    )  # fmt: skip
    (letter,) = admin.letters(admin.give(child))
    time.forward(days=7, minutes=1)
    Family(org.browser()).use(letter, status=400)


def test_a_guardian_who_forgot_the_password_gets_a_new_letter(org, admin):
    admin.notice()
    child = add(admin)
    family = admin.family(child)
    row = admin.parent(child)
    (letter,) = admin.letters(row)
    assert family.names()  # nothing changes before the letter is used
    other = Family(org.browser())
    body = {"code": letter["code"], "phone_digits": "3210"}
    assert other.call("POST", CHECK, body)["has_password"] is True
    other.use(letter, password=PASSWORD + "-two", username="meena.home")
    family.get("/family", 401)
    assert sign_in(org, "meena.home", NEW_PASSWORD) == 401
    assert sign_in(org, "meena.home", PASSWORD + "-two") == 200
    (_, used) = org.events("portal_letter.used")
    assert used.new_values == {"replaced": True}


def test_a_simple_password_or_a_used_name_keeps_the_letter(org, admin):
    admin.notice()
    (letter,) = admin.letters(admin.give(add(admin)))
    taken = org.person("teacher", 0).username
    visitor = Family(org.browser())
    visitor.use(letter, password="short", status=422)
    assert visitor.use(letter, username=taken, status=409)["code"] == "username_taken"
    visitor.use(letter)


def test_letters_need_a_phone_and_a_recent_proof_of_identity(time, admin):
    admin.notice()
    child = add(admin)
    row = admin.give(child)
    with tenant_transaction(admin.org.id) as db:
        db.execute(text("UPDATE guardians SET phone = NULL"))
    assert admin.parent(child)["phone_missing"]
    body = {"guardian_ids": [row["guardian_id"]], "school_id": str(admin.school_id)}
    admin.refused("POST", "/portal-letters", body, 409, "phone_missing")
    time.forward(minutes=11)
    admin.refused("POST", "/portal-letters", body, 403, "reauthentication_required")


def test_a_restricted_note_needs_someone_who_may_read_it(org, admin):
    admin.notice()
    child = add(admin)
    note = {"version": 0, "contact_note": "Not the uncle"}
    admin.call("PUT", f"/students/{child['id']}/restricted", note)
    role = org.custom_role(
        "portal.view", "portal.manage", "student.view", "student.view_all", "student.view_contacts"
    )
    clerk = Portal(org, org.person(role, 0))
    url, body = clerk.url(clerk.parent(child)), {"version": 0, "fees": True}
    clerk.refused("PUT", url, body, 409, "restricted_note")
    clerk.refused("PUT", url, {**body, "note_seen": True}, 409, "restricted_note")
    admin.refused("PUT", url, body, 409, "restricted_note")
    assert admin.give(child, note_seen=True)["state"] == "waiting"


def test_a_whole_section(org, admin):
    url = f"/sections/{admin.a['id']}/portal-access"
    add(admin, "Anu A")
    noted, given = add(admin, "Bala B"), add(admin, "Charu C")
    admin.refused("POST", url, {"fees": True}, 409, "notice_missing")
    admin.notice()
    note = {"version": 0, "contact_note": "Not the uncle"}
    admin.call("PUT", f"/students/{noted['id']}/restricted", note)
    admin.give(given)
    alone = add(admin, "Deepa D")
    with tenant_transaction(org.id) as db:
        gone = {"s": alone["id"]}
        db.execute(text("DELETE FROM guardian_links WHERE student_id = :s"), gone)
    seen = admin.call("POST", url, {"fees": False, "preview": True})
    assert not seen["saved"] and [x["student_name"] for x in seen["given"]] == ["Anu A"]
    assert {x["student_name"]: x["reason"] for x in seen["left_out"]} == {
        "Bala B": "restricted_note",
        "Charu C": "already_given",
        "Deepa D": "no_main_contact",
    }
    assert admin.get(url)[0]["state"] == "no_access"
    saved = admin.call("POST", url, {"fees": False})
    assert saved["saved"] and [x["state"] for x in saved["given"]] == ["waiting"]
    rows = admin.get(url)
    assert [(x["student_name"], x["state"], x["fees"]) for x in rows] == [
        ("Anu A", "waiting", False),
        ("Bala B", "no_access", False),
        ("Charu C", "waiting", True),
    ]
    letters = admin.letters(*[x for x in rows if x["state"] == "waiting"])
    assert len(letters) == 2 and len({x["code"] for x in letters}) == 2
    assert admin.call("POST", url, {"fees": False})["given"] == []


def test_who_sees_and_changes_access(org, admin):
    admin.notice()
    child = add(admin)
    admin.give(child)
    teacher = org.person("teacher", 0, 0)
    stranger = Portal(org, teacher)
    url = f"/sections/{admin.a['id']}/portal-access"
    stranger.get(url, 404)
    admin.assign(admin.a, teacher, day(-30))
    assert [x["student_name"] for x in stranger.get(url)] == ["Kavya Kumar"]
    stranger.call("POST", url, {"fees": True}, 403)
    assert stranger.parent(child)["state"] == "waiting"
    stranger.call("PUT", stranger.url(stranger.parent(child)), {"version": 1, "fees": False}, 403)
    accountant = Portal(org, org.person("accountant", 0))
    accountant.get(url, 403)


def test_fees_can_be_turned_off(org, admin):
    admin.notice()
    child = add(admin)
    family = admin.family(child)
    assert admin.give(child, fees=False)["version"] == 2
    assert [c["fees"] for c in family.home()["children"]] == [False]
    (event,) = org.events("portal_access.changed")
    assert event.old_values == {"fees": True}


def test_guardians_are_not_staff(org, admin):
    admin.notice()
    child = add(admin)
    family = admin.family(child)
    me = family.get("/me")
    owner = org.person("organization_administrator")
    listed = owner.browser.get("/users").json()["items"]
    assert me["id"] not in {u["id"] for u in listed}
    role = org.scope_json(org.role("teacher"), 0)
    assert owner.browser.post(f"/users/{me['id']}/assignments", json=role).status_code == 404
    assert owner.browser.get(f"/users/{me['id']}").status_code == 404
    family.get("/schools", 403)
    assert owner.browser.get("/family").status_code == 403


def test_a_suspended_school_gives_no_access(org, admin):
    admin.notice()
    child = add(admin)
    row = admin.give(child)
    owner = Portal(org, org.person("organization_administrator"))
    suspend(org, admin.school_id)
    owner.refused("PUT", admin.url(row), {"version": 1, "fees": False}, 409, "school_suspended")
    owner.letters(row, status=409)
    body = {"number": 1, "text": NOTICE * 2}
    owner.refused("PUT", f"/schools/{admin.school_id}/portal-notice", body, 409, "school_suspended")
