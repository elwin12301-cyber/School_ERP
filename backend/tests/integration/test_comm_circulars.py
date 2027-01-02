"""Story 1: circulars, who sees them, and the second person."""

from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from erp.core import clock
from erp.core.tenancy import tenant_transaction
from tests.comm_api import Comm, due, turned_on


def test_nothing_is_there_until_the_school_turns_it_on(world):
    org = world.org()
    admin = Comm(org, org.person("school_administrator", 0))
    admin.get(f"{admin.base}/circulars", 404)
    assert admin.get(f"{admin.base}/settings")["enabled"] is False
    admin.turn_on()
    assert admin.get(f"{admin.base}/circulars")["items"] == []


def test_a_section_circular_goes_at_once_to_those_families_only(world, mailbox):
    _org, admin = turned_on(world, "Kavya Kumar", sections=("A", "B"))
    other = admin.add("Ravi Iyer", section_id=admin.sections_[1]["id"])
    mine = admin.family(admin.kids["Kavya Kumar"])
    theirs = admin.family(other)

    counted = admin.call(
        "POST", f"{admin.base}/circular-count", {"to": "sections", "ids": [admin.a["id"]]}
    )
    assert counted == {"people": 1, "portal": 1, "email": 1, "unreached": 0}
    sent = admin.send(admin.a)
    assert sent["status"] == "sending" and sent["needs_approval"] is False

    (news,) = mine.get("/family/circulars")["items"]
    assert news["title"] == "Sports day" and news["seen"] is False
    assert theirs.get("/family/circulars")["items"] == []
    theirs.get(f"/family/circulars/{sent['id']}/file", 404)
    assert mine.call("POST", f"/family/circulars/{sent['id']}/seen")["seen"] is True

    (message,) = [m for m in mailbox if m.template == "written"]
    assert message.to == "kavya.parent@example.com"
    assert message.values["subject"] == "Sports day"
    (reached,) = admin.reached(sent)
    assert reached["seen"] and reached["name"] == "Parent of Kavya Kumar"
    assert reached["deliveries"] == [{"way": "email", "status": "sent", "reason": None}]


def test_a_school_circular_waits_for_another_person(world, mailbox):
    org, admin = turned_on(world)
    family = admin.family(admin.kids["Kavya Kumar"])
    row = admin.act(admin.write(to="school"), "send")
    assert row["status"] == "waiting" and row["needs_approval"] is True
    assert admin.act(row, "approve", 403)["code"] == "own_request"
    world.work()
    assert family.get("/family/circulars")["items"] == []

    principal = Comm(org, org.person("principal", 0, name="Priya Principal"))
    approved = principal.act(row, "approve")
    assert approved["approved_by"] == "Priya Principal"
    world.work()
    assert len(family.get("/family/circulars")["items"]) == 1


def test_a_changed_draft_is_approved_again_and_a_sent_one_never_changes(world):
    org, admin = turned_on(world)
    row = admin.act(admin.write(to="school"), "send")
    texts = [{"language": "en", "title": "Holiday", "body": "No school."}]
    changed = admin.call(
        "PATCH", f"/comm/circulars/{row['id']}", {"version": row["version"], "texts": texts}
    )
    assert changed["status"] == "draft" and changed["texts"][0]["title"] == "Holiday"

    sent = admin.send(admin.a)
    admin.call("PATCH", f"/comm/circulars/{sent['id']}", {"version": sent["version"] + 0}, 409)
    for statement in (
        "UPDATE circular_texts SET body = 'other' WHERE circular_id = :id",
        "DELETE FROM circular_texts WHERE circular_id = :id",
        "UPDATE circulars SET status = 'draft' WHERE id = :id",
    ):
        with pytest.raises(IntegrityError), tenant_transaction(org.id) as db:
            db.execute(text(statement), {"id": sent["id"]})


def test_withdrawing_takes_it_away(world):
    _org, admin = turned_on(world)
    family = admin.family(admin.kids["Kavya Kumar"])
    sent = admin.send(admin.a)
    found = admin.get(f"/comm/circulars/{sent['id']}")
    gone = admin.act(found, "withdraw", reason="Sent by mistake")
    assert gone["status"] == "withdrawn"
    assert family.get("/family/circulars")["items"] == []


def test_a_teacher_writes_only_to_their_own_section(world):
    org, admin = turned_on(world, sections=("A", "B"))
    teacher = admin.class_teacher()
    mine = Comm(org, teacher.person)
    other = admin.add("Ravi Iyer", section_id=admin.sections_[1]["id"])
    assert mine.act(mine.write(admin.a), "send")["status"] == "sending"
    mine.write(admin.sections_[1], status=404)
    mine.write(other, to="students", status=404)
    mine.write(to="school", status=404)
    mine.write(admin.a, kind="alert", status=403)
    assert len(mine.get(f"{mine.base}/circulars")["items"]) == 1


def test_answers(world):
    _org, admin = turned_on(world)
    family = admin.family(admin.kids["Kavya Kumar"])
    sent = admin.send(admin.a, answer_wanted=True)
    url = f"/family/circulars/{sent['id']}/answer"
    assert family.call("POST", url, {"answer": True})["answer"] is True
    assert admin.reached(sent)[0]["answer"] is True


def test_access_that_was_withdrawn_ends_at_once(world):
    _org, admin = turned_on(world)
    kid = admin.kids["Kavya Kumar"]
    family = admin.family(kid)
    admin.send(admin.a)
    admin.end(admin.parent(kid))
    answer = family.browser.get("/family/circulars")
    assert answer.status_code == 401 or answer.json()["items"] == []


def test_staff_get_their_own(world):
    org, admin = turned_on(world)
    teacher = org.person("teacher", 0, name="Tara Teacher")
    row = admin.act(admin.write(to="staff"), "send")
    Comm(org, org.person("principal", 0)).act(row, "approve")
    world.work()
    theirs = Comm(org, teacher)
    (news,) = theirs.get("/me/circulars")["items"]
    assert news["title"] == "Sports day"
    theirs.call("POST", f"/me/circulars/{news['id']}/seen")


def test_send_later(world):
    org, admin = turned_on(world)
    family = admin.family(admin.kids["Kavya Kumar"])
    admin.send(admin.a, send_at=(clock.now() + timedelta(hours=2)).isoformat())
    assert family.get("/family/circulars")["items"] == []
    due(org)
    assert len(family.get("/family/circulars")["items"]) == 1


def test_an_attached_file_reaches_only_those_who_were_told(world):
    _org, admin = turned_on(world, "Kavya Kumar", sections=("A", "B"))
    mine = admin.family(admin.kids["Kavya Kumar"])
    theirs = admin.family(admin.add("Ravi Iyer", section_id=admin.sections_[1]["id"]))
    row = admin.write(admin.a)
    url = f"/comm/circulars/{row['id']}/file"

    refused = admin.browser.put(url, files={"file": ("a.exe", b"MZ not a document")})
    assert refused.status_code == 422, refused.text
    attached = admin.browser.put(url, files={"file": ("a.pdf", b"%PDF-1.4 invented")})
    assert attached.status_code == 200, attached.text
    admin.act(attached.json(), "send")
    admin.org.world.work()

    path = f"/family/circulars/{row['id']}/file"
    assert mine.browser.get(path).content == b"%PDF-1.4 invented"
    assert theirs.browser.get(path).status_code == 404
    assert admin.browser.put(url, files={"file": ("b.pdf", b"%PDF-1.4 other")}).status_code >= 400
