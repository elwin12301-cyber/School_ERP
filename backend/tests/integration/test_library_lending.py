"""Stories 2 and 3: loans, returns, renewals and fines."""

from tests.library_api import day, turned_on


def later(org, admin, time, days):
    """Time passes; sessions of before have ended by then."""
    time.forward(days=days)
    return admin.as_person(org.person("school_administrator", 0))


def test_lend_renew_and_return(world):
    _org, admin = turned_on(world)
    loan = admin.lend("l1", "Kavya Kumar")
    assert loan["due_on"] == day(14) and loan["borrower"]["name"] == "Kavya Kumar"
    assert admin.lend("L1", "Bala B", status=409)["code"] == "not_available"
    url = f"/library/loans/{loan['id']}/renewals"
    renewed = admin.call("POST", url, {"version": loan["version"]})
    assert renewed["renewals"] == 1
    again = {"version": renewed["version"]}
    assert admin.call("POST", url, again, 409)["code"] == "no_renewal"
    back = admin.give_back("L1")
    assert back["loan"]["returned_on"] == day(0) and back["charge"] is None
    assert admin.give_back("L1", 409)["code"] == "not_available"


def test_over_the_limit_needs_a_reason(world):
    _org, admin = turned_on(
        world,
        students={"books": 1, "days": 14, "renewals": 1, "fine_per_day": 100},
    )
    admin.lend("L1", "Kavya Kumar")
    assert admin.lend("L2", "Kavya Kumar", status=409)["code"] == "limit_reached"
    admin.lend("L2", "Kavya Kumar", reason="For a project")
    card = admin.call("POST", f"{admin.desk}/cards", {"student_id": admin.id("Kavya Kumar")})
    assert len(card["loans"]) == 2 and card["limit"] == 1


def test_a_late_book_is_fined_once_into_the_fees(world, time):
    org, admin = turned_on(world)
    admin.lend("L1", "Kavya Kumar")
    admin = later(org, admin, time, 19)
    back = admin.give_back("L1")
    assert back["charge"]["amount"] == 500 and back["charge"]["state"] == "charged"
    (entry,) = [e for e in admin.account("Kavya Kumar")["entries"] if e["kind"] == "charge"]
    assert entry["amount"] == 500 and entry["fee_head"] == "Library"
    assert "Malgudi" not in str(entry)


def test_a_fine_has_a_highest_amount(world, time):
    org, admin = turned_on(
        world,
        students={"books": 2, "days": 1, "renewals": 0, "fine_per_day": 100, "highest_fine": 300},
    )
    admin.lend("L1", "Kavya Kumar")
    admin = later(org, admin, time, 30)
    assert admin.give_back("L1")["charge"]["amount"] == 300


def test_a_lost_book_and_the_second_person(world):
    org, admin = turned_on(world)
    loan = admin.lend("L1", "Kavya Kumar")
    body = {"kind": "lost", "reason": "Left on a bus", "version": loan["version"]}
    found = admin.call("POST", f"/library/loans/{loan['id']}/problem", body)
    assert found["charge"]["amount"] == 30_000
    (title,) = admin.get(f"{admin.base}/titles")["items"]
    assert title["free"] == 1
    asked = admin.act(found["charge"], "waive", reason="It was found")
    assert asked["state"] == "waiting"
    other = admin.as_person(org.person("school_administrator", 0))
    (request,) = other.get(f"/schools/{admin.school_id}/fee-requests?status=waiting")["items"]
    other.decide(request)
    (charge,) = admin.get(f"{admin.desk}/charges")["items"]
    assert charge["state"] == "waived"


def test_a_staff_fine_is_marked_paid_or_waived_by_another(world, time):
    org, admin = turned_on(world, staff={"books": 5, "days": 1, "renewals": 0, "fine_per_day": 200})
    worker = org.person("teacher", 0, name="Meena Teacher")
    staff = org.staff_record(worker)
    body = {"number": "L1", "staff_id": str(staff)}
    admin.call("POST", f"{admin.desk}/loans", body, 201)
    admin = later(org, admin, time, 4)
    charge = admin.give_back("L1")["charge"]
    assert (charge["amount"], charge["state"]) == (600, "open")
    asked = admin.act(charge, "waive", reason="Was on leave")
    url = f"/library/charges/{charge['id']}/decision"
    decision = {"approve": True, "version": asked["version"]}
    assert admin.call("POST", url, decision, 409)["code"] == "own_request"
    other = admin.as_person(org.person("principal", 0))
    assert other.get(f"{admin.desk}/charges")["items"]  # whoever approves sees what waits
    assert other.call("POST", url, decision)["state"] == "waived"


def test_the_transport_head_is_not_taken_over(world):
    _org, admin = turned_on(world)
    bus = admin.head("Transport", "optional")
    url = f"/transport/schools/{admin.school_id}/settings"
    body = {"enabled": True, "fee_head_id": bus["id"], "one_way_percent": 100,
            "warning_days": 30, "version": 0}  # fmt: skip
    admin.call("PUT", url, body)
    assert admin.settings(status=422, fee_head_id=bus["id"])["fields"] == {"fee_head_id": "in_use"}
    body |= {"fee_head_id": admin.head_["id"], "version": 1}
    assert admin.call("PUT", url, body, 422)["fields"] == {"fee_head_id": "in_use"}
