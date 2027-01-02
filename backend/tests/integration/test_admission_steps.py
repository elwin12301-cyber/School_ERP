"""Story 7: tests and interviews, never for classes 1 to 8."""

from datetime import timedelta

from tests.integration.test_admission_applying import form, opened, send
from tests.integration.test_admission_deciding import school_day


def planned(world):
    """An applicant of a class above 8, with steps turned on."""
    org, setup, staff, base, class_id = opened(world, documents=[], young=False, steps_on=True)
    family = org.browser()
    sent = send(family, setup, form(class_id)).json()
    family.post("/apply/open", json=sent)
    [line] = staff.get(f"{base}/applications").json()["items"]
    return org, setup, staff, base, family, class_id, line["id"]


def step(**values):
    return {
        "version": 0, "kind": "test", "on": str(school_day()), "starts_at": "10:00",
        "place": "Hall", "bring": "A pencil", "places": 1, **values,
    }  # fmt: skip


def test_a_class_1_to_8_has_no_test_or_interview(world):
    _, _, staff, _, class_id = opened(world, documents=[])
    refused = staff.put(f"/admission-classes/{class_id}/steps", json=step())
    assert refused.status_code == 409 and refused.json()["code"] == "screening_forbidden"


def test_a_time_is_not_filled_beyond_its_places(world):
    org, setup, staff, base, family, class_id, first = planned(world)
    other = org.browser()
    send(other, setup, form(class_id, name="Bina Rao"), "second")
    second = next(
        r["id"] for r in staff.get(f"{base}/applications").json()["items"] if r["id"] != first
    )
    made = staff.put(f"/admission-classes/{class_id}/steps", json=step())
    assert made.status_code == 200, made.text
    places = f"/admission-steps/{made.json()['id']}/places"
    both = staff.post(places, json={"application_ids": [first, second]})
    assert both.json()["code"] == "step_full"
    one = staff.post(places, json={"application_ids": [first]})
    assert one.json()["given"] == 1, one.text
    [mine] = family.get("/apply/application").json()["steps"]
    assert (mine["starts_at"], mine["place"], mine["bring"]) == ("10:00", "Hall", "A pencil")


def test_a_result_needs_a_reason_to_change_and_families_do_not_see_it(world):
    _, _, staff, base, family, class_id, id_ = planned(world)
    made = staff.put(f"/admission-classes/{class_id}/steps", json=step()).json()
    staff.post(f"/admission-steps/{made['id']}/places", json={"application_ids": [id_]})
    address = f"/admission-steps/{made['id']}/results/{id_}"
    first = staff.put(address, json={"version": 1, "marks": 4550, "absent": False})
    assert first.status_code == 200, first.text
    change = {"version": 2, "marks": 4700, "absent": False}
    assert staff.put(address, json=change).json()["code"] == "reason_required"
    assert staff.put(address, json={**change, "reason": "Added wrongly"}).status_code == 200
    [line] = staff.get(f"{base}/applications").json()["items"]
    assert line["result"] == "47"
    assert "4700" not in family.get("/apply/application").text


def test_a_result_is_not_recorded_before_the_day(world):
    _, _, staff, _, _, class_id, id_ = planned(world)
    later = step(on=str(school_day() + timedelta(days=3)), kind="interview")
    made = staff.put(f"/admission-classes/{class_id}/steps", json=later).json()
    staff.post(f"/admission-steps/{made['id']}/places", json={"application_ids": [id_]})
    address = f"/admission-steps/{made['id']}/results/{id_}"
    early = staff.put(address, json={"version": 1, "absent": True})
    assert early.json()["code"] == "not_held_yet"
