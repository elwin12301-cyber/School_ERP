"""Story 3: the office checks applications, asks for what is missing and changes them."""

from erp.core import clock
from tests.integration.test_admission_applying import PDF, form, opened, send


def applied(world, **sent):
    """A family's application to a class with an age limit, a previous class and a document."""
    org, setup, staff, base, class_id = opened(
        world,
        young=False,
        min_age_months=200,
        reference_date=str(clock.now().date()),
        previous_class="Class 7",
    )
    family = org.browser()
    answer = send(family, setup, form(class_id, **sent)).json()
    [line] = staff.get(f"{base}/applications").json()["items"]
    return org, staff, base, family, answer, f"/admission-applications/{line['id']}"


def outcomes(full):
    return {c["check"]: c["outcome"] for c in full["checks"]}


def test_the_list_says_what_is_left_to_do(world):
    _, staff, base, _, _, _ = applied(world)
    [line] = staff.get(f"{base}/applications").json()["items"]
    # Age is not met. The previous class is not known. Both are shown, neither refuses.
    assert (line["missing"], line["unmet"], line["checked"]) == (1, 1, False)
    assert len(staff.get(f"{base}/applications?missing=true").json()["items"]) == 1
    assert staff.get(f"{base}/applications?missing=false").json()["items"] == []
    assert staff.get(f"{base}/applications?state=admitted").json()["items"] == []
    assert len(staff.get(f"{base}/applications?q=anu").json()["items"]) == 1


def test_a_check_that_is_not_met_needs_a_reason(world):
    _, staff, _, _, _, address = applied(world)
    full = staff.get(address).json()
    assert outcomes(full) == {
        "age": "not_met",
        "previous_class": "not_known",
        "documents": "not_met",
    }
    assert full["state"] == "received"
    bare = staff.post(f"{address}/overrides", json={"check": "age", "reason": ""})
    assert bare.status_code == 422
    accepted = staff.post(
        f"{address}/overrides", json={"check": "age", "reason": "Invented reason"}
    )
    assert accepted.status_code == 200, accepted.text
    [age] = [c for c in accepted.json()["checks"] if c["check"] == "age"]
    assert age["override_reason"] == "Invented reason" and age["outcome"] == "not_met"
    # The application goes on without its documents.
    version = accepted.json()["version"]
    checked = staff.patch(address, json={"version": version, "checked": True})
    assert checked.status_code == 200 and checked.json()["checked"] is True
    stale = staff.patch(address, json={"version": version, "checked": False})
    assert stale.json()["code"] == "changed"


def test_a_met_check_cannot_be_overridden(world):
    _, staff, _, _, _, address = applied(world, previous_class="class 7")
    assert outcomes(staff.get(address).json())["previous_class"] == "met"
    refused = staff.post(
        f"{address}/overrides", json={"check": "previous_class", "reason": "Not needed"}
    )
    assert refused.json()["fields"] == {"check": "unknown"}


def test_the_family_sees_a_request_and_answers_it(world):
    _, staff, _, family, sent, address = applied(world)
    body = {"kind": "transfer_certificate", "note": "From the last school"}
    assert staff.post(f"{address}/document-requests", json=body).status_code == 201
    mine = family.post("/apply/open", json=sent).json()
    assert mine["requests"] == [{"kind": "transfer_certificate", "note": "From the last school"}]
    added = staff.post(
        f"{address}/documents",
        data={"kind": "transfer_certificate"},
        files={"file": ("tc.pdf", PDF, "application/pdf")},
    )
    assert added.status_code == 201, added.text
    assert added.json()["requests"][0]["done"] is True
    assert family.get("/apply/application").json()["requests"] == []


def test_a_new_code_ends_the_old_one(world):
    _, staff, _, family, sent, address = applied(world)
    assert family.post("/apply/open", json=sent).status_code == 200
    code = staff.post(f"{address}/code").json()["code"]
    assert family.get("/apply/application").status_code == 401
    assert family.post("/apply/open", json=sent).json()["code"] == "wrong_code"
    right = {"number": sent["number"], "code": code}
    assert family.post("/apply/open", json=right).status_code == 200


def test_changes_are_recorded_without_the_values(world):
    org, staff, _, _, _, address = applied(world)
    version = staff.get(address).json()["version"]
    changed = staff.patch(address, json={"version": version, "full_name": "Anu Iyer"})
    assert changed.json()["full_name"] == "Anu Iyer"
    assert all("Iyer" not in str(e) for e in org.events())
    withdrawn = staff.patch(
        address,
        json={"version": changed.json()["version"], "withdraw": True, "reason": "Moved away"},
    )
    assert withdrawn.json()["state"] == "withdrawn"
    late = staff.post(f"{address}/document-requests", json={"kind": "photograph"})
    assert late.json()["code"] == "status_conflict"
