"""Stories 4 and 5: who got on, the news of it, and what a family sees."""

from tests.comm_api import Comm
from tests.portal_api import Portal
from tests.transport_api import day, turned_on

KID, OTHER = "Kavya Kumar", "Bala B"


def riding(world, **settings):
    org, admin = turned_on(world, **settings)
    attendant = org.person("other_staff", 0, 0, name="Latha Helper")
    crew = admin.crew("Latha", "attendant", user_id=str(attendant.id))
    admin.route = admin.change_route(
        admin.get(f"{admin.base}/routes")["items"][0], attendant_id=crew["id"]
    )
    admin.allocate(KID)
    admin.allocate(OTHER)
    return org, admin, admin.as_person(attendant)


def family_of(org, admin, name):
    portal = Portal(org, admin.person)
    portal.notice()
    return portal.family(admin.kids[name])


def test_the_attendant_marks_today_and_nothing_else(world):
    org, admin, latha = riding(world)
    mine = latha.get("/me/trips")["items"]
    assert [(t["direction"], t["students"]) for t in mine] == [("morning", 2), ("afternoon", 2)]
    trip = latha.open()
    trip = latha.mark(trip, KID, "boarded")
    trip = latha.mark(trip, KID, "boarded")  # saving twice records it once
    shown = {s["name"]: (s["mark"], s["by"]) for s in trip["students"]}
    assert shown == {KID: ("boarded", "Latha Helper"),
                     OTHER: (None, None)}  # fmt: skip
    latha.get(f"{admin.base}/routes", 403)
    latha.open(on=-1, status=404)
    stranger = admin.as_person(org.person("other_staff", 0, 0))
    stranger.open(status=404)
    assert stranger.get("/me/trips")["items"] == []


def test_a_correction_after_closing_needs_the_office_and_a_reason(world):
    _org, admin, latha = riding(world)
    trip = latha.mark(latha.open(), KID, "boarded")
    trip = latha.close(trip)
    assert trip["closed"]
    assert latha.mark(trip, OTHER, "boarded", status=409)["code"] == "trip_closed"
    assert admin.mark(trip, OTHER, "boarded", status=409)["code"] == "trip_closed"
    trip = admin.mark(trip, OTHER, "boarded", reason="Came in late")
    assert {s["mark"] for s in trip["students"]} == {"boarded"}


def test_a_family_sees_only_their_own_child(world):
    org, admin, latha = riding(world)
    latha.mark(latha.open(), OTHER, "boarded")
    family = family_of(org, admin, KID)
    url = f"/family/children/{admin.id(KID)}/transport"
    found = family.get(url)
    assert found["using"] and found["route"] == "North" and found["marks"] == []
    assert found["board"] == {"stop": "Anna Nagar", "at": "07:30"}
    assert found["driver"] == "Murugan" and found["vehicle"] == "TN 01 AB 1234"
    assert OTHER not in str(found)
    family.get(f"/family/children/{admin.id(OTHER)}/transport", 404)


def messaging(org, admin):
    comm = Comm(org, admin.person)
    comm.school_id = admin.school_id
    comm.turn_on(quiet_from="00:00", quiet_to="23:59")
    return comm


def test_did_not_board_is_told_when_the_trip_closes(world):
    org, admin, latha = riding(world)
    family = family_of(org, admin, OTHER)
    comm = messaging(org, admin)
    url = f"{comm.base}/rules"
    rule = next(r for r in comm.get(url)["items"] if r["event"] == "missed_bus")
    comm.call("PUT", f"{url}/missed_bus", {"version": rule["version"], "on": True})
    trip = latha.mark(latha.open(), KID, "boarded")
    world.work()
    assert family.get("/family/circulars")["items"] == []
    latha.close(trip)
    world.work()
    world.work()
    (item,) = family.get("/family/circulars")["items"]
    assert OTHER in item["body"] and KID not in item["body"]


def test_a_notice_to_a_route_reaches_its_families_only(world):
    org, admin, _latha = riding(world)
    admin.end({"allocation": admin.get(f"{admin.base}/allocations")["items"][0]}, -1)
    (left,) = [a for a in admin.get(f"{admin.base}/allocations")["items"] if a["ends_on"] is None]
    comm = messaging(org, admin)
    family = family_of(org, admin, left["student_name"])
    row = comm.send(admin.route, to="routes")
    assert len(comm.reached(row)) == 1
    assert len(family.get("/family/circulars")["items"]) == 1


def test_another_vehicle_for_the_day(world):
    org, admin, latha = riding(world)
    trip = admin.open()
    spare = admin.vehicle("TN 05 S 5")
    body = {"vehicle_id": spare["id"], "driver_id": trip["driver_id"],
            "attendant_id": trip["attendant_id"], "reason": "Breakdown",
            "version": trip["version"]}  # fmt: skip
    changed = admin.call("PUT", f"/transport/trips/{trip['id']}", body)
    assert changed["vehicle_id"] == spare["id"]
    latha.call("PUT", f"/transport/trips/{trip['id']}", body, 403)
    assert org.events("transport_trip.changed")[0].new_values["on"] == day()
