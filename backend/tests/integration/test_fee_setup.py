"""Stories 1 and 2: plans, and charging students."""

import pytest

from tests.fee_api import Fees
from tests.student_api import day


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def admin(org):
    return Fees(org, org.person("school_administrator", 0))


def test_a_plan_shows_the_total_of_each_class_and_can_be_copied(admin):
    admin.school("Anu A", charge=False)
    bus = admin.head("Bus", "optional")
    found = admin.plan({admin.tuition["id"]: (123_400, 100_000), bus["id"]: (50_000, 0)})
    (row,) = found["classes"]
    assert row["total"] == 273_400 and row["charged_students"] == 0
    following = admin.year("Next", day(201), day(500))
    body = {"to_year_id": following["id"], "increase_percent": 10, "round_to": 1_000}
    url = f"{admin.plan_url}/copy"
    shown = admin.call("POST", url, {**body, "preview": True})
    assert sorted(a["amount"] for a in shown["classes"][0]["amounts"]) == [55_000, 110_000, 136_000]
    empty = admin.get(f"/academic-years/{following['id']}/fee-plan")
    assert empty["instalments"] == [] and empty["version"] == 0
    copied = admin.call("POST", url, body)
    assert copied["classes"][0]["total"] == 301_000
    admin.refused("POST", url, body, 409, "in_use")
    admin.call("DELETE", f"/academic-years/{following['id']}", status=204)


def test_a_class_is_charged_once(org, admin):
    admin.school("Anu A", "Bala B", charge=False)
    preview = admin.charge(preview=True)
    assert (preview["students"], preview["charges"], preview["total"]) == (2, 4, 400_000)
    assert admin.numbers("Anu A") == (0, 0, 0)
    assert admin.charge()["total"] == 400_000
    again = admin.charge()
    assert (again["students"], again["already_charged"]) == (0, 4)
    assert admin.numbers("Anu A") == (200_000, 100_000, 0)
    assert len(org.events("fee.charged")) == 2


def test_new_optional_and_later_students(admin):
    admin.school("Anu A", charge=False)
    entry, bus = admin.head("Admission", "new_students"), admin.head("Bus", "optional")
    amounts = {admin.tuition["id"]: (100_000, 100_000), entry["id"]: (50_000, 0)}
    admin.plan({**amounts, bus["id"]: (20_000, 20_000)})
    admin.charge()
    assert admin.numbers("Anu A")[0] == 250_000  # joined during the year, before the first due date
    late = admin.add("Late L", section_id=admin.a["id"], joined_on=day(-5))
    admin.kids["Late L"] = late
    admin.charge()
    assert admin.numbers("Late L")[0] == 100_000  # only what is due after joining
    url = f"/students/{admin.id('Anu A')}/optional-fees"
    chosen = {"year_id": admin.year_["id"], "fee_head_ids": [bus["id"]]}
    found = admin.call("PUT", url, chosen)
    assert found["optional_fees"] == [{"fee_head_id": bus["id"], "name": "Bus", "chosen": True}]
    assert found["balance"] == 250_000  # choosing does not charge by itself
    misses = f"/campuses/{admin.campuses[0]}/fee-mismatches?year_id={admin.year_['id']}"
    assert [(m["full_name"], m["kind"]) for m in admin.get(misses)] == [
        ("Anu A", "optional_changed")
    ]
    admin.charge()
    assert admin.numbers("Anu A")[0] == 290_000 and admin.get(misses) == []


def test_changing_a_plan_never_changes_what_families_owe(admin):
    admin.school("Anu A")
    admin.plan({admin.tuition["id"]: (100_000, 150_000)})
    assert admin.numbers("Anu A")[0] == 200_000
    misses = f"/campuses/{admin.campuses[0]}/fee-mismatches?year_id={admin.year_['id']}"
    (row,) = admin.get(misses)
    assert (row["kind"], row["charged"], row["planned"]) == ("plan_changed", 200_000, 250_000)
    found = admin.get(admin.plan_url)
    body = {"version": found["version"], "instalments": found["instalments"][:1]}
    admin.refused("PUT", f"{admin.plan_url}/instalments", body, 409, "plan_in_use")
    moved = [{**p, "due_on": day(5 + i)} for i, p in enumerate(found["instalments"])]
    body = {"version": found["version"], "instalments": moved}
    admin.refused("PUT", f"{admin.plan_url}/instalments", body, 409, "plan_in_use")


def test_a_single_charge_needs_a_reason_and_is_made_once(admin):
    admin.school("Anu A", charge=False)
    book = admin.head("Books", "optional")
    body = {"fee_head_id": book["id"], "year_id": admin.year_["id"], "amount": 4_550}
    body |= {"due_on": day(), "reason": "Lost library book"}
    url = f"/students/{admin.id('Anu A')}/fee-charges"
    for _ in range(2):
        found = admin.keyed(url, body, key="the-same-request")
    assert found["balance"] == 4_550 and len(found["entries"]) == 1
    admin.keyed(url, {k: v for k, v in body.items() if k != "reason"}, 422)
    admin.keyed(url, {**body, "amount": 1.5}, 422)


def test_who_may_set_up_and_charge(org, admin):
    admin.school("Anu A")
    head = {"name": "X", "applies_to": "optional"}
    for role, allowed in (("accountant", False), ("principal", False), ("teacher", None)):
        person = admin.as_person(org.person(role, 0))
        answer = person.browser.post(f"/schools/{admin.school_id}/fee-heads", json=head)
        assert answer.status_code == 403
        seen = person.browser.get(admin.plan_url).status_code
        assert seen == (200 if allowed is False else 403)
