"""Story 4: offers, the waiting list, answers and draws."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from zoneinfo import ZoneInfo

from erp.core import clock
from erp.modules.admissions import forms
from tests.integration.test_admission_applying import form, opened, send


def applied(world, number=3):
    """A class of two seats with applications from different families."""
    org, setup, staff, base, class_id = opened(world, documents=[])
    family = org.browser()
    sent = [
        send(family, setup, form(class_id, name=f"Child {n}"), f"k{n}").json()
        for n in range(number)
    ]
    lines = staff.get(f"{base}/applications").json()["items"]
    ids = {line["number"]: line["id"] for line in lines}
    return org, staff, base, class_id, sent, [ids[one["number"]] for one in sent]


def school_day(offset=0):
    """The date where the school is, which is not the server's late in the evening."""
    return clock.now().astimezone(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=offset)


def day(offset=7):
    return str(school_day(offset))


def decide(staff, base, ids, kind="offer", **more):
    body = {"application_ids": ids, "kind": kind, "reason": "Invented reason", **more}
    if kind == "offer":
        body.setdefault("last_day", day())
    return staff.post(f"{base}/decisions", json=body)


def test_seats_are_not_passed_without_a_reason(world):
    _, staff, base, _, _, ids = applied(world)
    assert decide(staff, base, ids[:2]).status_code == 200
    more = decide(staff, base, ids[2:])
    assert more.json()["code"] == "seats_full"
    allowed = decide(staff, base, ids[2:], over_seats_reason="Twin of an offered child")
    assert allowed.status_code == 200, allowed.text
    assert allowed.json()[0]["state"] == "offered"


def test_the_last_seat_is_not_given_twice_at_once(world):
    _, staff, base, _, _, ids = applied(world)
    assert decide(staff, base, ids[:1]).status_code == 200  # one of two seats is left
    with ThreadPoolExecutor(2) as pool:
        answers = list(pool.map(lambda one: decide(staff, base, [one]), ids[1:]))
    assert sorted(a.status_code for a in answers) == [200, 409], [a.text for a in answers]
    [refused] = [a for a in answers if a.status_code == 409]
    assert refused.json()["code"] == "seats_full"


def test_an_offer_needs_a_last_day_that_has_not_passed(world):
    _, staff, base, _, _, ids = applied(world, 1)
    bare = decide(staff, base, ids, last_day=None)
    assert bare.json()["fields"] == {"last_day": "required"}
    old = decide(staff, base, ids, last_day=day(-2))
    assert old.json()["fields"] == {"last_day": "past_date"}


def test_the_family_answers_and_a_declined_seat_is_free_again(world):
    org, staff, base, _, sent, ids = applied(world)
    decide(staff, base, ids[:2])
    decide(staff, base, ids[2:], "waiting")
    family = org.browser()
    mine = family.post("/apply/open", json=sent[0]).json()
    assert mine["state"] == "offer" and mine["offer_last_day"] == day()
    # Reasons and places on the list are not the family's to see.
    assert "Invented reason" not in str(mine)
    declined = family.post("/apply/application/offer", json={"accept": False})
    assert declined.json()["state"] == "not_selected", declined.text
    again = family.post("/apply/application/offer", json={"accept": True})
    assert again.json()["code"] == "status_conflict"
    assert decide(staff, base, ids[2:]).status_code == 200
    full = staff.get(f"/admission-applications/{ids[2]}").json()
    assert [d["kind"] for d in full["decisions"]] == ["waiting", "offer"]
    accepted = staff.post(f"/admission-applications/{ids[1]}/offer-answer", json={"accept": True})
    assert accepted.json()["state"] == "accepted"
    round_id = staff.get(f"{base}/rounds").json()[0]["id"]
    [seats] = staff.get(f"/admission-rounds/{round_id}/seats").json()
    assert (seats["offered"], seats["accepted"], seats["free"]) == (1, 1, 0)


def test_an_expired_offer_holds_no_seat(world, monkeypatch):
    org, staff, base, _, sent, ids = applied(world)
    decide(staff, base, ids[:2], last_day=day(0))
    # Only the school's day moves on, so that nobody's session runs out.
    later = school_day(2)
    monkeypatch.setattr(forms, "today", lambda _ctx: later)
    round_id = staff.get(f"{base}/rounds").json()[0]["id"]
    [seats] = staff.get(f"/admission-rounds/{round_id}/seats").json()
    assert (seats["offered"], seats["free"]) == (0, 2)
    late = staff.post(f"/admission-applications/{ids[0]}/offer-answer", json={"accept": True})
    assert late.json()["code"] == "offer_expired"
    family = org.browser()
    assert family.post("/apply/open", json=sent[0]).json()["state"] == "offer_expired"


def test_the_waiting_list_keeps_an_order_that_a_person_changes(world):
    _, staff, base, class_id, _, ids = applied(world)
    decide(staff, base, ids, "waiting")
    address = f"/admission-classes/{class_id}/waiting-list"
    assert [line["id"] for line in staff.get(address).json()] == ids
    part = staff.put(address, json={"application_ids": ids[:2], "reason": "Old page"})
    assert part.json()["code"] == "changed"
    turned = staff.put(address, json={"application_ids": ids[::-1], "reason": "Sibling here"})
    assert [line["id"] for line in turned.json()] == ids[::-1]


def test_a_draw_is_kept_and_another_needs_a_reason(world):
    org, staff, _, class_id, sent, _ = applied(world)
    address = f"/admission-classes/{class_id}/draws"
    first = staff.post(address, json={})
    assert first.status_code == 201, first.text
    assert sorted(first.json()["participants"]) == sorted(one["number"] for one in sent)
    assert staff.post(address, json={}).json()["fields"] == {"reason": "required"}
    staff.post(address, json={"reason": "The first was held too early"})
    kept = staff.get(address).json()
    assert len(kept) == 2 and kept[0]["participants"] == first.json()["participants"]
    # A draw decides nothing by itself.
    family = org.browser()
    assert family.post("/apply/open", json=sent[0]).json()["state"] == "received"
