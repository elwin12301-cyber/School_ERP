"""Story 3: charges follow the allocation; taking one back needs a second person."""

from tests.transport_api import day, turned_on


def decide(org, admin, count):
    """Another administrator approves every waiting request."""
    other = admin.as_person(org.person("school_administrator", 0))
    url = f"/schools/{admin.school_id}/fee-requests?status=waiting"
    waiting = other.get(url)["items"]
    assert len(waiting) == count
    for asked in waiting:
        other.decide(asked)


def test_each_instalment_still_to_come_is_charged_once(world):
    _org, admin = turned_on(world)
    made = admin.allocate("Kavya Kumar", board=0, leave=1)
    assert made["charged"] == 2 and made["reversals_asked"] == 0
    assert admin.charged("Kavya Kumar") == [80_000, 80_000]  # the dearer stop
    assert admin.mismatches() == []


def test_one_way_pays_the_share_the_school_set(world):
    _org, admin = turned_on(world, one_way_percent=60)
    admin.allocate("Kavya Kumar", leave=None)
    assert admin.charged("Kavya Kumar") == [30_000, 30_000]


def test_mid_year_pays_from_the_next_instalment(world):
    _org, admin = turned_on(world)
    assert admin.allocate("Kavya Kumar", start=30)["charged"] == 1


def test_an_amount_must_be_set_first(world):
    _org, admin = turned_on(world)
    route = admin.save_stops(admin.add_route("South"), "Temple")
    answer = admin.allocate("Kavya Kumar", route=route, status=409)
    assert answer["code"] == "no_amount"
    assert admin.get(f"{admin.base}/allocations")["items"] == []


def test_stopping_asks_for_the_later_charges_to_be_taken_back(world):
    org, admin = turned_on(world)
    made = admin.allocate("Kavya Kumar")
    ended = admin.end(made, 20)  # the first instalment falls before this
    assert ended["reversals_asked"] == 1 and ended["charged"] == 0
    assert admin.charged("Kavya Kumar") == [50_000, 50_000]  # until it is approved
    (row,) = admin.mismatches()
    assert row["waiting_approval"] and row["expected"] is None
    decide(org, admin, 1)
    assert admin.mismatches() == [] and admin.numbers("Kavya Kumar")[0] == 50_000


def test_a_new_stop_is_charged_after_the_approval(world):
    org, admin = turned_on(world)
    made = admin.allocate("Kavya Kumar")
    admin.end(made, -1)
    assert admin.allocate("Kavya Kumar", board=1, leave=1)["charged"] == 0
    decide(org, admin, 2)
    assert {(m["charged"], m["expected"]) for m in admin.mismatches()} == {(None, 80_000)}
    body = {"student_ids": [admin.id("Kavya Kumar")]}
    assert admin.call("POST", f"{admin.base}/mismatches/charge", body)["charged"] == 2
    assert admin.mismatches() == []


def test_the_class_plan_leaves_the_transport_head_alone(world):
    _org, admin = turned_on(world)
    admin.allocate("Kavya Kumar")
    admin.charge()
    assert admin.charged("Kavya Kumar") == [50_000, 50_000]
    assert admin.charged("Bala B") == []


def test_only_those_who_set_fees_see_amounts(world):
    org, admin = turned_on(world)
    url = f"{admin.base}/amounts?year_id={admin.year_['id']}"
    assert [i["amount"] for i in admin.get(url)["items"]] == [50_000, 80_000]
    admin.as_person(org.person("principal", 0)).get(url, 403)
    assert admin.as_person(org.person("accountant", 0)).get(url)["items"]


def test_a_student_who_left_is_neither_listed_nor_charged_again(world):
    _org, admin = turned_on(world)
    admin.allocate("Kavya Kumar", start=-1)
    stay = admin.student(admin.kids["Kavya Kumar"])["admissions"][0]
    body = {"version": stay["version"], "last_day": day(-1), "reason": "moved_away"}
    admin.call("POST", f"/admissions/{stay['id']}/leaving", body)
    # The office has not ended the allocation.
    assert admin.get(f"{admin.base}/trips")["items"] == []
    assert {m["expected"] for m in admin.mismatches()} == {None}
    send = {"student_ids": [admin.id("Kavya Kumar")]}
    assert admin.call("POST", f"{admin.base}/mismatches/charge", send)["charged"] == 0
