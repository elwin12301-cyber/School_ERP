"""Story 1: titles, copies, labels, import and stock checks."""

import base64

from erp.adapters import spreadsheet
from tests.library_api import turned_on


def sheet(*rows):
    headings = ["number", "name", "authors", "subject", "language", "price"]
    data = spreadsheet.write("Books", headings, rows)
    return base64.b64encode(data).decode()


def test_a_title_shows_how_many_copies_are_free(world):
    _org, admin = turned_on(world)
    (found,) = admin.get(f"{admin.base}/titles?q=narayan")["items"]
    assert (found["copies"], found["free"]) == (2, 2)
    assert admin.get(f"{admin.base}/titles?q=l2")["items"]
    labels = admin.get(f"/library/titles/{admin.book['id']}/labels")["items"]
    assert [x["number"] for x in labels] == ["L1", "L2"]


def test_a_number_is_not_used_twice(world):
    _org, admin = turned_on(world)
    body = {"campus_id": str(admin.campuses[0]), "numbers": ["l1"]}
    answer = admin.call("POST", f"/library/titles/{admin.book['id']}/copies", body, 422)
    assert answer["fields"] == {"numbers": "taken"}
    body = {"campus_id": str(admin.campuses[0]), "numbers": [], "count": 2}
    made = admin.call("POST", f"/library/titles/{admin.book['id']}/copies", body, 201)
    assert len(made["items"]) == 4


def test_nothing_is_imported_while_a_row_is_wrong(world):
    _org, admin = turned_on(world)
    url = f"{admin.desk}/imports"
    good = ["I1", "Swami and Friends", "R. K. Narayan", "Fiction", "English", 120]
    body = {"file_name": "books.xlsx", "file_base64": sheet(good, ["L1", "", "x", "y", "z", "a"])}
    answer = admin.call("POST", url, {**body, "save": True})
    assert not answer["saved"]
    assert {(f["row"], f["column"]) for f in answer["faults"]} == {
        (3, "name"), (3, "number"), (3, "price")}  # fmt: skip
    assert admin.get(f"{admin.base}/titles?q=swami")["items"] == []
    body["file_base64"] = sheet(good, ["I2", *good[1:]])
    checked = admin.call("POST", url, {**body, "save": False})
    assert (checked["saved"], checked["titles"], checked["copies"]) == (False, 1, 2)
    assert admin.call("POST", url, {**body, "save": True})["saved"]
    (found,) = admin.get(f"{admin.base}/titles?q=swami")["items"]
    assert found["free"] == 2


def test_missing_copies_are_written_off_by_a_second_person(world):
    org, admin = turned_on(world)
    check = admin.call("POST", f"{admin.desk}/stock-checks", {}, 201)
    assert admin.call("POST", f"{admin.desk}/stock-checks", {}, 409)["code"] == "check_open"
    url = f"/library/stock-checks/{check['id']}"
    assert admin.call("POST", f"{url}/scans", {"number": "L1"})["note"] is None
    body = {"action": "close", "version": check["version"]}
    closed = admin.call("POST", f"{url}/actions", body)
    assert closed["expected"] == 2 and [c["number"] for c in closed["missing"]] == ["L2"]
    decision = {"approve": True, "version": closed["version"]}
    assert admin.call("POST", f"{url}/write-off", decision, 409)["code"] == "own_request"
    other = admin.as_person(org.person("principal", 0))
    assert other.get(f"{admin.desk}/stock-checks")["items"]  # whoever approves can open it
    assert other.call("POST", f"{url}/write-off", decision)["approved"]
    (found,) = admin.get(f"{admin.base}/titles")["items"]
    assert (found["copies"], found["free"]) == (2, 1)
    admin.lend("L2", "Kavya Kumar", status=409)


def test_who_may_change_the_catalogue(world):
    org, admin = turned_on(world)
    librarian = admin.as_person(org.person("librarian", 0))
    librarian.title("Panchatantra")
    admin.as_person(org.person("principal", 0)).title("No", 403)
    admin.as_person(org.person("teacher", 0)).get(f"{admin.base}/titles", 403)
