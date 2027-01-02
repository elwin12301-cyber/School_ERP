"""Story 2: routes, stops, seats and who rides."""

from tests.transport_api import day, turned_on


def test_a_student_is_listed_from_the_day_they_start(world):
    _org, admin = turned_on(world)
    made = admin.allocate("Kavya Kumar")
    assert made["allocation"]["route_name"] == "North"
    (row,) = admin.get(f"{admin.base}/allocations")["items"]
    assert row["student_name"] == "Kavya Kumar" and row["ends_on"] is None
    (route,) = admin.get(f"{admin.base}/routes")["items"]
    assert route["students"] == 1 and route["seats"] == 30
    trips = admin.get(f"{admin.base}/trips")["items"]
    assert [(t["direction"], t["students"]) for t in trips] == [("morning", 1), ("afternoon", 1)]


def test_never_more_students_than_seats(world):
    _org, admin = turned_on(world, seats=1)
    admin.allocate("Kavya Kumar", leave=None)
    assert admin.allocate("Bala B", leave=None, status=409)["code"] == "no_seat"
    admin.allocate("Bala B", board=None)  # the afternoon seat is free
    small = admin.vehicle("TN 09 Z 1", seats=1)
    other = admin.save_stops(admin.add_route("South", vehicle_id=small["id"]), "Temple")
    assert other["seats"] == 1


def test_no_two_places_in_one_direction(world):
    _org, admin = turned_on(world)
    first = admin.allocate("Kavya Kumar")
    assert admin.allocate("Kavya Kumar", status=409)["code"] == "overlaps"
    ended = admin.end(first, 0)
    assert ended["allocation"]["ends_on"] == day(0)
    admin.allocate("Kavya Kumar", start=1)


def test_a_used_stop_cannot_be_removed(world):
    _org, admin = turned_on(world)
    admin.allocate("Kavya Kumar", board=1, leave=1)
    answer = admin.save_stops(admin.get(f"{admin.base}/routes")["items"][0], "New", status=409)
    assert answer["code"] == "in_use"
