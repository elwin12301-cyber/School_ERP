"""Story 2: places in classes, roll numbers and subject choices."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from tests.student_api import Records, day


@pytest.fixture
def admin(world):
    org = world.org()
    return Records(org, org.person("school_administrator", 0))


def test_a_move_keeps_the_dates_of_both_places(admin):
    _, _, a, b = admin.ready("A", "B")
    kavya, arjun = admin.add(), admin.add("Arjun Rao")
    admin.enrol(a, kavya, arjun)
    twice = {"student_ids": [kavya["id"]], "starts_on": day(-5)}
    fields = admin.refused("POST", f"/sections/{b['id']}/students", twice, 409, "has_place")
    assert fields["item"] == "Kavya Kumar"
    place = admin.student(kavya)["place"]
    body = {"version": 1, "section_id": b["id"], "starts_on": day(-10)}
    admin.call("POST", f"/enrolments/{place['id']}/move", body)
    assert admin.listed(a, -11) == ["Arjun Rao", "Kavya Kumar"]
    assert admin.listed(a, -10) == ["Arjun Rao"] and admin.listed(b, -10) == ["Kavya Kumar"]
    assert admin.listed(b, -11) == []


def test_removing_a_coming_move_restores_the_place(admin):
    _, _, a, b = admin.ready("A", "B")
    kavya = admin.add(section_id=a["id"])
    move = {"version": 1, "section_id": b["id"], "starts_on": day(7)}
    coming = admin.call("POST", f"/enrolments/{kavya['place']['id']}/move", move)
    assert admin.listed(a) == ["Kavya Kumar"] and admin.listed(b, 7) == ["Kavya Kumar"]
    admin.call("DELETE", f"/enrolments/{coming['id']}", status=204)
    assert admin.listed(a, 7) == ["Kavya Kumar"]
    admin.call("DELETE", f"/enrolments/{kavya['place']['id']}", status=409)


def test_too_few_seats_is_a_warning(admin):
    _, _, a = admin.ready("A")
    admin.call("PATCH", f"/sections/{a['id']}", {"version": 1, "capacity": 1})
    one, two = admin.add("One Child"), admin.add("Two Child")
    body = {"student_ids": [one["id"], two["id"]], "starts_on": day()}
    url = f"/sections/{a['id']}/students"
    assert admin.refused("POST", url, body, 409, "section_full") == {"seats": "1"}
    assert admin.listed(a) == []
    admin.call("POST", url, {**body, "over_capacity": True}, 201)


def test_two_places_at_once_never_succeed(admin):
    _, _, a, b = admin.ready("A", "B")
    kavya = admin.add()

    def ask(section):
        body = {"student_ids": [kavya["id"]], "starts_on": day()}
        return admin.browser.post(f"/sections/{section['id']}/students", json=body).status_code

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(ask, (a, b))) == [201, 409]


def test_roll_numbers(admin):
    _, _, a, b = admin.ready("A", "B")
    people = [admin.add(n, section_id=a["id"]) for n in ("Zoya A", "Anu B", "Mani C")]
    url = f"/sections/{a['id']}/roll-numbers"
    preview = admin.call("POST", url, {"order": "name", "preview": True})
    assert [x["full_name"] for x in preview] == ["Anu B", "Mani C", "Zoya A"]
    assert admin.student(people[0])["place"]["roll_number"] is None
    admin.call("POST", url, {"order": "name"})
    mani = admin.student(people[2])["place"]
    assert mani["roll_number"] == 2
    change = {"version": mani["version"], "roll_number": 1}
    admin.refused("PATCH", f"/enrolments/{mani['id']}", change, 409, "roll_number_taken")
    move = {"version": mani["version"], "section_id": b["id"], "starts_on": day()}
    admin.call("POST", f"/enrolments/{mani['id']}/move", move)
    admin.call("POST", url, {"order": "admission_number"})
    numbers = {x["full_name"]: x["place"]["roll_number"] for x in admin.search()}
    assert numbers["Zoya A"] == 1 and numbers["Anu B"] == 3  # 2 stays with the one who left


def test_choices_come_from_the_class(admin):
    year, item, a = admin.ready("A")
    english, music, art = admin.subjects("English", "Music", "Art")
    taught = admin.teach(year, item, english, optional=(music, art))
    ids = {s["name"]: s["id"] for s in taught["subjects"]}
    science = {"name": "Science", "class_subject_ids": [ids["Art"]]}
    inside = f"/academic-years/{year['id']}/classes/{item['id']}"
    combination = admin.call("POST", f"{inside}/combinations", science, 201)
    student = admin.add(section_id=a["id"])
    url = f"/enrolments/{student['place']['id']}/choices"
    assert admin.get(f"/sections/{a['id']}/students")["needs_choices"] == 1
    offered = admin.get(url)["offered"]
    assert [x["name"] for x in offered["optional_subjects"]] == ["Art", "Music"]
    wrong = {"version": 0, "class_subject_ids": [ids["English"]]}
    admin.call("PUT", url, wrong, 422)
    chosen = {
        "version": 0,
        "class_subject_ids": [ids["Music"]],
        "combination_id": combination["id"],
    }
    saved = admin.call("PUT", url, chosen)
    assert saved["subjects"] == ["Art", "English", "Music"]
    assert admin.get(f"/sections/{a['id']}/students")["needs_choices"] == 0
    # Academic setup now knows that the subject is used (research R5).
    without = {
        "version": admin.year_class(year, item)["version"],
        "subjects": [{"subject_id": english["id"], "requirement": "compulsory"}],
    }
    shown = admin.call("PUT", f"{inside}/subjects", {**without, "preview": True})
    assert shown["changes"][0]["affected_students"] == 2
    admin.refused("PUT", f"{inside}/subjects", without, 409, "in_use")
    off = {"version": 1, "status": "inactive"}
    admin.refused("PATCH", f"/combinations/{combination['id']}", off, 409, "in_use")
    section = {"version": admin.get(f"/sections/{a['id']}")["version"], "status": "inactive"}
    admin.refused("PATCH", f"/sections/{a['id']}", section, 409, "in_use")
    admin.refused("DELETE", f"/sections/{a['id']}", None, 409, "in_use")


def test_places_follow_new_dates_of_the_year(admin):
    year, _, a = admin.ready("A")
    student = admin.add(section_id=a["id"])
    url = f"/academic-years/{year['id']}"
    now = admin.get(url)
    longer = {"version": now["version"], "ends_on": day(220)}
    admin.call("PATCH", url, longer)
    assert admin.student(student)["place"]["ends_on"] == day(220)
    late = {"version": now["version"] + 1, "starts_on": day(-20)}
    admin.refused("PATCH", url, late, 409, "in_use")
