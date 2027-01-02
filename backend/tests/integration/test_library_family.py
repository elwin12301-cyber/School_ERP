"""Story 4: the queue, the messages and what a family or a member of staff sees."""

from tests.comm_api import Comm
from tests.library_api import morning, turned_on
from tests.portal_api import Portal


def test_a_returned_book_waits_for_the_first_in_the_queue(world, time):
    org, admin = turned_on(world, "Kavya Kumar", "Bala B", "Chitra C", hold_days=2)
    admin.lend("L1", "Kavya Kumar")
    admin.reserve(admin.book, "Bala B", 422)  # a copy is free
    admin.lend("L2", "Kavya Kumar")
    admin.reserve(admin.book, "Bala B")
    admin.reserve(admin.book, "Chitra C")
    assert admin.reserve(admin.book, "Bala B", 409)["code"] == "already_reserved"
    back = admin.give_back("L1")
    assert back["held_for"]["name"] == "Bala B"
    assert admin.lend("L1", "Chitra C", status=409)["code"] == "not_available"
    time.forward(days=4)
    morning(org, admin)
    admin = admin.as_person(org.person("school_administrator", 0))
    items = admin.get(f"{admin.desk}/reservations")["items"]
    assert [(x["borrower"]["name"], x["state"]) for x in items] == [("Chitra C", "ready")]
    admin.lend("L1", "Chitra C")
    assert admin.get(f"{admin.desk}/reservations")["items"] == []


def test_a_family_sees_and_reserves_for_its_own_child(world):
    org, admin = turned_on(world, "Kavya Kumar", "Bala B")
    admin.lend("L1", "Bala B")
    admin.lend("L2", "Bala B")
    portal = Portal(org, admin.who)
    portal.notice()
    family = portal.family(admin.kids["Kavya Kumar"]).browser
    url = f"/family/children/{admin.id('Kavya Kumar')}/library"
    assert family.get(url).json()["loans"] == []
    (found,) = family.get(f"{url}/titles").json()["items"]
    assert found["free"] == 0
    made = family.post(f"{url}/reservations", json={"title_id": found["id"]})
    assert made.status_code == 201, made.text
    (held,) = made.json()["reservations"]
    assert "Bala" not in made.text
    assert family.delete(f"{url}/reservations/{held['id']}").status_code == 204
    other = f"/family/children/{admin.id('Bala B')}/library"
    assert family.get(other).status_code == 404


def test_a_member_of_staff_sees_their_own(world):
    org, admin = turned_on(world)
    worker = org.person("teacher", 0, name="Meena Teacher")
    staff = org.staff_record(worker)
    admin.call("POST", f"{admin.desk}/loans", {"number": "L1", "staff_id": str(staff)}, 201)
    mine = worker.browser.get("/me/library").json()
    assert [x["title"] for x in mine["loans"]] == ["Malgudi Days"]
    other = org.person("teacher", 0)
    assert other.browser.get("/me/library").json()["loans"] == []


def test_digital_items_open_for_their_audience_only(world):
    org, admin = turned_on(world)
    body = {"name": "Staff handbook", "subject": "Work", "staff": True, "families": False,
            "file_base64": "JVBERi0xLjQgaW52ZW50ZWQ=", "may_share": False}  # fmt: skip
    assert admin.call("POST", f"{admin.base}/digital", body, 422)
    item = admin.call("POST", f"{admin.base}/digital", {**body, "may_share": True}, 201)
    worker = org.person("teacher", 0)
    org.staff_record(worker)
    assert worker.browser.get(f"/me/library/digital/{item['id']}/file").status_code == 200
    portal = Portal(org, admin.who)
    portal.notice()
    family = portal.family(admin.kids["Kavya Kumar"]).browser
    url = f"/family/children/{admin.id('Kavya Kumar')}/library"
    assert family.get(url).json()["digital"] == []
    assert family.get(f"{url}/digital/{item['id']}/file").status_code == 404


def test_messages_name_no_book(world, time):
    org, admin = turned_on(
        world, students={"books": 2, "days": 1, "renewals": 0, "fine_per_day": 0}
    )
    comm = Comm(org, admin.who)
    comm.turn_on()
    url = f"{comm.base}/rules/book_overdue"
    comm.call("PUT", url, {"on": True, "send_at": None, "text": None, "version": 0})
    admin.lend("L1", "Kavya Kumar")
    time.forward(days=2)
    morning(org, admin)
    comm = Comm(org, org.person("school_administrator", 0))
    (row,) = comm.get(f"{comm.base}/circulars")["items"]
    assert row["kind"] == "automatic" and "Malgudi" not in str(row)
