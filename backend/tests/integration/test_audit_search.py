"""Story 8: searching the history (FR-035)."""

from datetime import timedelta

from erp.core import clock


def test_a_role_change_can_be_found(world):
    org = world.org()
    owner = org.person("organization_administrator", name="Owner Name")
    teacher = org.person("teacher", 0)
    body = org.scope_json(org.role("librarian"), 0)
    owner.browser.post(f"/users/{teacher.id}/assignments", json=body)
    now = clock.now()
    query = {
        "target_id": str(teacher.id),
        "action": "assignment.created",
        "from": (now - timedelta(minutes=5)).isoformat(),
        "to": (now + timedelta(minutes=5)).isoformat(),
    }
    found = owner.browser.get("/audit-events", params=query).json()["items"]
    assert len(found) == 1
    event = found[0]
    assert (event["actor_label"], event["actor_id"]) == ("Owner Name", str(owner.id))
    assert event["new_values"]["role"] == "Librarian"
    assert event["new_values"]["person"] == "Asha Example"
    assert event["school_id"] == str(org.schools[0].id)
    query["to"] = query["from"]
    assert owner.browser.get("/audit-events", params=query).json()["items"] == []


def test_school_administrators_see_their_school_only(world):
    org = world.org()
    owner = org.person("organization_administrator")
    actor = org.person("school_administrator", 0)
    here, there = org.person("teacher", 0), org.person("teacher", 1)
    for person in (here, there):
        owner.browser.post(f"/users/{person.id}/deactivate")
    owner.browser.patch("/organization", json={"name": "Renamed"})
    seen = actor.browser.get("/audit-events").json()["items"]
    assert {e["target_id"] for e in seen} == {str(here.id)}
    everything = owner.browser.get("/audit-events").json()["items"]
    assert {"user.deactivated", "organization.updated"} <= {e["action"] for e in everything}


def test_paging_reaches_every_event_once(world):
    org = world.org()
    owner = org.person("organization_administrator")
    for n in range(7):
        owner.browser.patch("/organization", json={"name": f"Name {n}"})
    seen, cursor = [], None
    while True:
        params = {"limit": 3, **({"cursor": cursor} if cursor else {})}
        page = owner.browser.get("/audit-events", params=params).json()
        seen += [e["id"] for e in page["items"]]
        cursor = page["next_cursor"]
        if cursor is None:
            break
    assert len(seen) == len(set(seen)) == 7
    assert owner.browser.get("/audit-events", params={"cursor": "junk"}).status_code == 422


def test_there_is_no_way_to_change_history(app):
    for path, item in app.openapi()["paths"].items():
        if "audit" in path:
            assert set(item) == {"get"}
