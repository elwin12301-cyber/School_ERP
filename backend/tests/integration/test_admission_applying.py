"""Story 2: a family applies, comes back, and the office enters others."""

from datetime import timedelta

from erp.core import clock
from tests.integration.test_admission_rounds import NOTICE, add_class, new_round, start

PDF = b"%PDF-1.4 invented certificate"


def opened(world, **asks):
    """A school with an open round of one class."""
    org, setup, staff, base = start(world)
    round_ = new_round(staff, setup, base)
    wanted = {"young": True, "documents": ["birth_certificate"], **asks}
    added = add_class(staff, setup, round_["id"], **wanted).json()
    assert staff.put(f"{base}/notice", json={"number": 0, "text": NOTICE}).status_code == 200
    address = f"/admission-rounds/{round_['id']}"
    assert staff.patch(address, json={"version": 1, "status": "open"}).status_code == 200
    return org, setup, staff, base, added["id"]


def form(round_class_id, name="Anu Rao", **values):
    return {
        "round_class_id": round_class_id,
        "full_name": name,
        "born_on": str(clock.now().date() - timedelta(days=13 * 366)),
        "gender": "female",
        "guardians": [{"name": "Meena Rao", "relationship": "mother", "phone": "98765 00000"}],
        "notice_number": 1,
        "is_parent": True,
        **values,
    }


def send(browser, setup, body, key="first"):
    address = f"/apply/schools/{setup.school_id}/applications"
    return browser.post(address, json=body, headers={"Idempotency-Key": key})


def test_a_family_applies_and_comes_back(world):
    org, setup, staff, base, class_id = opened(world)
    family = org.browser()
    [school] = family.get("/apply/schools").json()
    assert school["notice"]["text"] == NOTICE
    assert school["rounds"][0]["classes"][0]["round_class_id"] == class_id
    sent = send(family, setup, form(class_id))
    assert sent.status_code == 201, sent.text
    number, code = sent.json()["number"], sent.json()["code"]
    assert number.startswith("ADM-") and len(code.replace("-", "")) == 12

    # Nothing is open to someone who only sent it.
    assert family.get("/apply/application").status_code == 401
    mine = family.post("/apply/open", json={"number": number, "code": code.lower()})
    assert mine.status_code == 200, mine.text
    assert mine.json()["state"] == "missing" and mine.json()["missing"] == ["birth_certificate"]
    added = family.post(
        "/apply/application/documents",
        data={"kind": "birth_certificate"},
        files={"file": ("birth.pdf", PDF, "application/pdf")},
    )
    assert added.status_code == 201, added.text
    assert added.json()["state"] == "received" and added.json()["missing"] == []

    [line] = staff.get(f"{base}/applications").json()["items"]
    assert line["number"] == number and line["missing"] == 0
    full = staff.get(f"/admission-applications/{line['id']}").json()
    assert full["source"] == "family" and full["guardians"][0]["phone"] == "+919876500000"
    document = full["documents"][0]["id"]
    opened_file = staff.get(f"/applicant-documents/{document}")
    assert opened_file.content == PDF and "attachment" in opened_file.headers["content-disposition"]
    assert all("Anu" not in str(e) for e in org.events())

    assert family.post("/apply/close").status_code == 204
    assert family.get("/apply/application").status_code == 401


def test_sending_twice_gives_one_application_with_a_new_code(world):
    org, setup, staff, base, class_id = opened(world)
    family, body = org.browser(), form(class_id)
    first, again = send(family, setup, body).json(), send(family, setup, body).json()
    assert first["number"] == again["number"] and first["code"] != again["code"]
    assert len(staff.get(f"{base}/applications").json()["items"]) == 1
    old = family.post("/apply/open", json={"number": first["number"], "code": first["code"]})
    assert old.json()["code"] == "wrong_code"


def test_five_wrong_codes_block_the_number(world):
    org, setup, _, _, class_id = opened(world)
    family = org.browser()
    sent = send(family, setup, form(class_id)).json()
    wrong = {"number": sent["number"], "code": "AAAA-BBBB-CCCC"}
    invented = {"number": "ADM-2000-9999", "code": "AAAA-BBBB-CCCC"}
    assert family.post("/apply/open", json=invented).json()["code"] == "wrong_code"
    for _ in range(5):
        assert family.post("/apply/open", json=wrong).json()["code"] == "wrong_code"
    right = {"number": sent["number"], "code": sent["code"]}
    assert family.post("/apply/open", json=right).status_code == 429


def test_what_a_family_may_not_send(world):
    org, setup, _staff, _, class_id = opened(world)
    family = org.browser()
    for number, (values, field) in enumerate(
        (
            ({"is_parent": False}, "is_parent"),
            ({"born_on": str(clock.now().date() + timedelta(days=2))}, "born_on"),
            ({"guardians": [{"name": "X", "relationship": "father", "phone": "12"}]}, "guardians"),
            ({"social_category": "Any"}, "social_category"),
        )
    ):
        answer = send(family, setup, form(class_id, **values), f"k{number}")
        assert list(answer.json().get("fields", {})) == [field], (field, answer.text)
    unread = send(family, setup, form(class_id, notice_number=7), "k9")
    assert unread.json()["code"] == "changed"
    assert send(family, setup, {**form(class_id), "aadhaar": "1"}, "k10").status_code == 422


def test_a_closed_round_takes_only_late_applications_of_the_office(world):
    org, setup, staff, base, class_id = opened(world)
    round_id = staff.get(f"{base}/rounds").json()[0]["id"]
    staff.patch(f"/admission-rounds/{round_id}", json={"version": 2, "status": "closed"})
    refused = send(org.browser(), setup, form(class_id))
    assert refused.json()["code"] == "round_closed"
    entry = {k: v for k, v in form(class_id).items() if k != "is_parent"} | {"source": "office"}
    asked = staff.post(f"{base}/applications", json=entry)
    assert asked.json()["fields"] == {"late_reason": "required"}
    entry["late_reason"] = "Moved to the town last week"
    entered = staff.post(f"{base}/applications", json=entry)
    assert entered.status_code == 201, entered.text
    twice = staff.post(f"{base}/applications", json=entry)
    assert twice.json()["code"] == "possible_duplicate"
    second = staff.post(f"{base}/applications", json={**entry, "confirm_duplicate": True}).json()
    assert second["probable_duplicates"] == [entered.json()["id"]]


def test_the_public_pages_limit_one_sender(world):
    org, setup, _, _, class_id = opened(world)
    family = org.browser()
    for number in range(20):
        body = form(class_id, name=f"Child {number}")
        assert send(family, setup, body, f"n{number}").status_code == 201
    more = send(family, setup, form(class_id, name="One more"), "n20")
    assert more.json()["code"] == "too_many_attempts"


def test_a_harmful_file_is_refused(world, monkeypatch):
    from erp.adapters import malware
    from erp.core.errors import invalid

    org, setup, _, _, class_id = opened(world)
    family = org.browser()
    sent = send(family, setup, form(class_id)).json()
    family.post("/apply/open", json={"number": sent["number"], "code": sent["code"]})

    def refuse(_data):
        raise invalid("file", "unsafe")

    monkeypatch.setattr(malware, "scan", refuse)
    answer = family.post(
        "/apply/application/documents",
        data={"kind": "photograph"},
        files={"file": ("x.pdf", PDF, "application/pdf")},
    )
    assert answer.json()["fields"] == {"file": "unsafe"}
    assert family.get("/apply/application").json()["documents"] == []
