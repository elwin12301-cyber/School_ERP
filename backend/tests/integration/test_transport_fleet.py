"""Stories 1 and 6: vehicles, crew, papers, maintenance, safety events and places."""

from datetime import UTC, datetime

from tests.comm_api import due
from tests.transport_api import Transport, day, turned_on


def test_nothing_until_it_is_turned_on(world):
    org = world.org()
    admin = Transport(org, org.person("school_administrator", 0))
    admin.get(f"{admin.base}/vehicles", 404)
    assert admin.get(f"{admin.base}/settings")["enabled"] is False
    admin.settings(enabled=True)
    assert admin.get(f"{admin.base}/vehicles") == {"items": []}


def test_vehicle_numbers_are_unique_and_changes_are_versioned(world):
    _org, admin = turned_on(world)
    answer = admin.vehicle(status=422)
    assert answer["fields"] == {"registration": "taken"}
    url = f"/transport/vehicles/{admin.bus['id']}"
    body = {k: v for k, v in admin.bus.items() if k not in ("id", "papers_due")}
    assert admin.call("PUT", url, body | {"seats": 40})["seats"] == 40
    admin.call("PUT", url, body, 409)


def test_papers_falling_due_and_a_reason_for_an_ended_one(world, mailbox):
    org, admin = turned_on(world)
    old = admin.vehicle("TN 02 CD 5678")
    admin.paper(-1, vehicle_id=old["id"])
    admin.paper(10, "Licence", crew_id=admin.driver["id"])
    admin.paper(200, "Permit", vehicle_id=old["id"])
    due = admin.get(f"{admin.base}/papers?due=true")["items"]
    assert [(p["kind"], p["owner"]) for p in due] == [
        ("Insurance", "TN 02 CD 5678"),
        ("Licence", "Murugan"),
    ]
    admin.change_route(admin.route, 422, vehicle_id=old["id"])
    assert admin.change_route(admin.route, vehicle_id=old["id"], reason="Renewal applied for")
    assert org.events("transport_route.saved")[-1].new_values["reason"] == "Renewal applied for"
    # A renewal replaces the old paper.
    admin.paper(300, vehicle_id=old["id"])
    assert [p["kind"] for p in admin.get(f"{admin.base}/papers?due=true")["items"]] == ["Licence"]


def test_a_licence_is_shown_only_after_confirming_and_is_recorded(world):
    org, admin = turned_on(world)
    driver = admin.crew("Selvam", licence_number="TN-123456")
    assert driver["licence_number"] is None
    url = f"/transport/crew/{driver['id']}/licence"
    assert admin.call("POST", url)["licence_number"] == "TN-123456"
    assert "TN-123456" not in str([e.new_values for e in org.events()])
    assert org.events("transport_licence.viewed")[0].new_values == {"name": "Selvam"}
    org.stale(admin.person)
    assert admin.call("POST", url, status=403)["code"] == "reauthentication_required"


def test_maintenance_and_safety_events(world):
    _org, admin = turned_on(world)
    url = f"/transport/vehicles/{admin.bus['id']}/maintenance"
    body = {"on": day(), "kind": "service", "what": "Oil", "cost": 250_000,
            "next_due_on": day(90)}  # fmt: skip
    admin.call("POST", url, body, 201)
    assert [m["cost"] for m in admin.get(url)["items"]] == [250_000]
    event = {
        "route_id": admin.route["id"], "at": datetime.now(UTC).isoformat(), "kind": "breakdown",
        "what": "Flat tyre", "action": "Second bus sent", "told": "Parents of the route",
    }  # fmt: skip
    admin.call("POST", f"{admin.base}/events", event, 201)
    (shown,) = admin.get(f"{admin.base}/events")["items"]
    assert shown["by"] == "Anita Admin" and shown["what"] == "Flat tyre"


def test_a_vehicle_place_comes_from_the_provider_and_ages(world):
    _org, admin = turned_on(world, provider="invented", key_id="key", secret="right")
    url = f"/transport/vehicles/{admin.bus['id']}/device"
    assert admin.call("PUT", url, {"device_id": "DEV-1"})["latitude"] is None
    (place,) = admin.get(f"{admin.base}/positions")["items"]
    assert place["latitude"] is not None and place["old"] is False
    admin.call("PUT", url, {"device_id": "DEV-7777"})
    (place,) = admin.get(f"{admin.base}/positions")["items"]
    assert place["old"] is True
    # The service failing keeps the last known place.
    admin.call("PUT", url, {"device_id": "DEV-9999"})
    (place,) = admin.get(f"{admin.base}/positions")["items"]
    assert place["latitude"] is None and place["old"] is True


def test_who_may_see_and_change(world):
    org, admin = turned_on(world)
    principal = admin.as_person(org.person("principal", 0))
    assert principal.get(f"{admin.base}/vehicles")["items"]
    principal.vehicle("TN 03 EF 1", status=403)
    teacher = admin.as_person(org.person("teacher", 0, 0))
    teacher.get(f"{admin.base}/vehicles", 403)
    elsewhere = admin.as_person(org.person("school_administrator", 1))
    elsewhere.get(f"{admin.base}/vehicles", 404)
    assert elsewhere.call("GET", f"/transport/vehicles/{admin.bus['id']}/maintenance", status=404)


def test_a_copy_of_a_paper_is_kept_and_read_back(world):
    _org, admin = turned_on(world)
    paper = admin.paper(30, vehicle_id=admin.bus["id"])
    assert paper["has_file"] is False
    url = f"/transport/papers/{paper['id']}/file"
    sent = {"file": ("a.pdf", b"%PDF-1.4 invented")}
    answer = admin.browser.put(url, files=sent)
    assert answer.status_code == 200 and answer.json()["has_file"]
    found = admin.browser.get(url)
    assert found.content == b"%PDF-1.4 invented"
    assert found.headers["content-type"] == "application/pdf"
    assert admin.browser.put(url, files={"file": ("a.txt", b"words")}).status_code == 422


def test_those_who_manage_transport_are_emailed_once(world, mailbox):
    org, admin = turned_on(world)
    admin.paper(5, vehicle_id=admin.bus["id"])
    due(org, "transport_papers")
    assert mailbox.count("transport_papers") == 1
    assert mailbox.last("transport_papers").values["count"] == "1"
    due(org, "transport_papers")
    assert mailbox.count("transport_papers") == 1
