"""Story 7: dates and times of papers (FR-028)."""

import pytest

from tests.exam_api import Exams, day


@pytest.fixture
def admin(world):
    org = world.org()
    return Exams(org, org.person("school_administrator", 0)).ready_for_exams("Anu A")


def paper(person, subject, on=-29, start="09:00", end="12:00", **extra):
    times = {"on": day(on), "starts_at": start, "ends_at": end}
    return {"class_subject_id": person.subject[subject], **times, **extra}


def save(person, *papers, version=0, status=200):
    url = f"/exams/{person.half['id']}/timetable/{person.item['id']}"
    return person.call("PUT", url, {"version": version, "papers": list(papers)}, status)


def test_papers_of_a_class(admin):
    saved = save(admin, paper(admin, "Science", -28), paper(admin, "Maths", room="Hall"))
    assert [p["on"] for p in saved["papers"]] == [day(-29), day(-28)] and saved["version"] == 1
    teacher = admin.as_person(admin.org.person("teacher", 0))
    shown = teacher.get(f"/exams/{admin.half['id']}/timetable")
    assert shown["classes"][0]["papers"][0]["room"] == "Hall"
    save(teacher, version=1, status=403)
    save(admin, status=409)
    assert save(admin, version=1)["papers"] == []


def test_wrong_times(admin):
    for wrong, problem in (
        (paper(admin, "Maths", -40), "outside_dates"),
        (paper(admin, "Maths", start="12:00", end="09:00"), "before_start"),
        ({**paper(admin, "Maths"), "class_subject_id": admin.area["id"]}, "unknown_subject"),
    ):
        assert save(admin, wrong, status=422)["fields"] == {"papers": problem}
    save(admin, {**paper(admin, "Maths"), "starts_at": "25:00"}, status=422)


def test_overlapping_papers(admin):
    both = (paper(admin, "Maths"), paper(admin, "Science", start="11:00", end="13:00"))
    answer = save(admin, *both, status=409)
    assert answer["code"] == "papers_overlap" and answer["fields"]["item"] == "Maths, Science"
    save(admin, both[0], paper(admin, "Science", start="12:00", end="13:00"))
    # Nobody takes Art, so it may be at the same time as Maths.
    at_once = (paper(admin, "Maths"), paper(admin, "Art"))
    save(admin, *at_once, version=1)
    place = admin.kids["Anu A"]["place"]["id"]
    chosen = {"version": 0, "class_subject_ids": [admin.subject["Art"]]}
    admin.call("PUT", f"/enrolments/{place}/choices", chosen)
    assert save(admin, *at_once, version=2, status=409)["fields"]["item"] == "Maths, Art"


def test_days_off_are_shown(admin):
    holiday = {"kind": "holiday", "name": "F", "starts_on": day(-29), "ends_on": day(-29)}
    admin.call("POST", f"/academic-years/{admin.year_['id']}/calendar-days", holiday, 201)
    assert save(admin, paper(admin, "Maths"))["days_off"] == [day(-29)]


def test_the_dates_of_an_exam_follow_its_papers(admin):
    save(admin, paper(admin, "Maths"))
    url = f"/exams/{admin.half['id']}"
    answer = admin.call("PATCH", url, {"version": 1, "starts_on": day(-28)}, 422)
    assert answer["fields"] == {"starts_on": "papers_outside"}
