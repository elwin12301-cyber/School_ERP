"""Story 4: a guardian and a teacher write to each other."""

from tests.comm_api import Comm, turned_on

KID = "Kavya Kumar"


def talking(world):
    org, admin = turned_on(world)
    kid = admin.kids[KID]
    family = admin.family(kid)
    teacher = admin.class_teacher()
    (found,) = family.get(f"/family/children/{kid['id']}/teachers")["items"]
    assert found["teaches"] == "Class teacher"
    body = {"teacher_id": found["user_id"], "body": "Kavya will be late."}
    started = family.call("POST", f"/family/children/{kid['id']}/threads", body)
    return org, admin, family, Comm(org, teacher.person), kid, started["thread"]["id"]


def test_both_write_and_only_they_read(world, mailbox):
    org, admin, family, teacher, _kid, thread = talking(world)
    world.work()
    (mine,) = teacher.get("/me/threads")["items"]
    assert mine["unread"] == 1 and mine["student_name"] == KID
    opened = teacher.get(f"/me/threads/{thread}")
    assert opened["messages"][0]["body"] == "Kavya will be late."
    teacher.call("POST", f"/me/threads/{thread}/messages", {"body": "Thank you."})
    seen = family.get(f"/family/threads/{thread}")
    assert [m["body"] for m in seen["messages"]] == ["Kavya will be late.", "Thank you."]
    assert seen["messages"][0]["seen"] is True
    # No address or number of the other side anywhere.
    assert "phone" not in str(seen) and "@" not in str(seen)
    assert all(set(m.values) == {"school"} for m in mailbox if m.template == "school_news")

    other = Comm(org, org.person("teacher", 0))
    other.get(f"/me/threads/{thread}", 404)
    admin.get(f"/me/threads/{thread}", 404)
    stranger = admin.family(admin.add("Ravi Iyer", section_id=admin.a["id"]))
    stranger.get(f"/family/threads/{thread}", 404)


def test_a_leader_reads_only_with_a_reason(world):
    org, admin, _family, _teacher, _kid, thread = talking(world)
    principal = Comm(org, org.person("principal", 0))
    (row,) = principal.get(f"{admin.base}/threads")["items"]
    assert row["messages"] == 1
    url = f"/comm/threads/{thread}/open"
    principal.call("POST", url, {"reason": ""}, 422)
    assert principal.call("POST", url, {"reason": "A complaint"})["may_write"] is False
    admin.get(f"{admin.base}/threads", 403)


def test_a_teacher_writes_only_to_families_of_their_students(world):
    org, _admin, _family, teacher, kid, _thread = talking(world)
    (contact,) = teacher.get("/me/thread-contacts")["items"]
    assert contact["student_id"] == kid["id"]
    stranger = Comm(org, org.person("teacher", 0))
    assert stranger.get("/me/thread-contacts")["items"] == []
    body = {"guardian_id": contact["guardian_id"], "student_id": kid["id"], "body": "Hello"}
    stranger.call("POST", "/me/threads", body, 404)
    teacher.call("POST", "/me/threads", body)
