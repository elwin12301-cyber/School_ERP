"""Stories 7 and 8: documents, consents and houses (FR-030 to FR-032)."""

import asyncio
import io

import pytest
from PIL import Image

from erp.core.request_context import LARGE_UPLOADS, large_upload
from erp.core.settings import get_settings
from tests.student_api import Records, day

EICAR = rb"X5O!P%@AP[4\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def admin(org):
    return Records(org, org.person("school_administrator", 0))


def test_documents_are_checked_protected_and_every_viewing_recorded(org, admin):
    _, _, a = admin.ready("A")
    child = admin.add(section_id=a["id"])
    url = f"/students/{child['id']}/documents"
    pdf = b"%PDF-1.4 invented"
    row = admin.upload(url, pdf, "a.pdf", name="Birth certificate")
    picture = io.BytesIO()
    exif = Image.Exif()
    exif[0x010E] = "SECRET PLACE"
    Image.new("RGB", (80, 60), "blue").save(picture, "JPEG", exif=exif)
    second = admin.upload(url, picture.getvalue(), "a.jpg", name="Report card")
    assert second["media_type"] == "image/jpeg"
    for bad in (EICAR, b"MZ program", b"GIF89a"):
        admin.upload(url, bad, "a.pdf", 422, name="X")
    file = admin.browser.get(f"/student-documents/{row['id']}/file")
    assert file.content == pdf and file.headers["cache-control"] == "no-store"
    assert file.headers["content-disposition"].startswith("attachment")
    assert "sandbox" in file.headers["content-security-policy"]
    assert b"SECRET" not in admin.browser.get(f"/student-documents/{second['id']}/file").content
    viewed = org.events("document.viewed")
    assert [e.new_values["document"] for e in viewed] == ["Birth certificate", "Report card"]

    teacher = org.person("teacher", 0)
    admin.assign(a, teacher, day(-1))
    own = Records(org, teacher)
    assert "ocument" not in own.browser.get(f"/students/{child['id']}").text
    assert own.browser.get(url).status_code == 403
    assert own.browser.get(f"/student-documents/{row['id']}/file").status_code == 403

    stored = list((get_settings().upload_dir / str(org.id) / "document").glob("*"))
    admin.call("DELETE", f"/student-documents/{row['id']}", status=204)
    org.world.work()
    left = list((get_settings().upload_dir / str(org.id) / "document").glob("*"))
    assert (len(stored), len(left)) == (2, 1)


def test_a_certificate_copy_cannot_be_deleted(admin):
    child = admin.add()
    url = f"/admissions/{child['admissions'][0]['id']}"
    admin.call("POST", f"{url}/leaving", {"version": 1, "last_day": day(-1), "reason": "other"})
    copy = admin.upload(f"/students/{child['id']}/documents", b"%PDF-1", "a.pdf", name="TC")
    body = {"version": 2, "number": "1", "issued_on": day(), "document_id": copy["id"]}
    saved = admin.call("PUT", f"{url}/transfer-certificate", body)
    assert saved["certificate"]["document_id"] == copy["id"]
    admin.refused("DELETE", f"/student-documents/{copy['id']}", None, 409, "in_use")


def test_consents_keep_every_answer(admin):
    child = admin.add()
    school = f"/schools/{admin.school_id}/consent-purposes"
    purpose = admin.call("POST", school, {"name": "Photographs", "description": "Website"}, 201)
    url = f"/students/{child['id']}/consents"
    who = child["contacts"]["guardians"][0]["guardian"]["id"]
    base = {"guardian_id": who, "on": day(), "method": "paper"}
    admin.call("POST", url, {**base, "state": "given"}, 422)
    admin.call("POST", url, {**base, "state": "received"}, 201)
    for state in ("given", "withdrawn"):
        answer = {**base, "state": state, "purpose_id": purpose["id"]}
        found = admin.call("POST", url, answer, 201)
    assert {p["name"]: p["state"] for p in found["present"]} == {
        None: "received",
        "Photographs": "withdrawn",
    }
    assert [h["state"] for h in found["history"]] == ["withdrawn", "given", "received"]
    assert found["history"][0]["guardian_name"] == "Meena Kumar"


def test_houses(admin):
    _, _, a = admin.ready("A")
    people = [admin.add(f"Child {i}", section_id=a["id"]) for i in range(5)]
    houses = f"/schools/{admin.school_id}/houses"
    assert admin.get(houses) == [] and admin.search()[0]["house_name"] is None
    admin.call("POST", f"/sections/{a['id']}/houses", {}, 409)
    red, _ = (admin.call("POST", houses, {"name": n}, 201) for n in ("Red", "Blue"))
    admin.refused("POST", houses, {"name": "Red"}, 409, "name_taken")
    stay = people[0]["admissions"][0]
    chosen = admin.student(people[0])["admissions"][0]
    change = {"version": chosen["version"], "house_id": red["id"]}
    admin.call("PATCH", f"/admissions/{stay['id']}", change)
    shared = admin.call("POST", f"/sections/{a['id']}/houses", {})
    assert sorted(h["students"] for h in shared["houses"]) == [2, 3]
    assert admin.search(text="Child 0")[0]["house_name"] == "Red"
    admin.refused("DELETE", f"/houses/{red['id']}", None, 409, "in_use")


def test_large_files_only_where_they_belong(admin):
    child = admin.add()
    big = b"%PDF-" + b"0" * (3 * 1024 * 1024)
    admin.upload(f"/students/{child['id']}/documents", big, "a.pdf", name="Large")
    answer = admin.browser.put("/organization/logo", files={"file": ("a.png", big)})
    assert answer.status_code == 413 and answer.json()["code"] == "file_refused"
    huge = b"%PDF-" + b"0" * (12 * 1024 * 1024)
    form = {"files": {"file": ("a.pdf", huge)}, "data": {"name": "X"}}
    assert admin.browser.post(f"/students/{child['id']}/documents", **form).status_code == 413


def test_only_a_few_large_files_are_read_at_once():
    async def check():
        place = large_upload()
        for _ in range(LARGE_UPLOADS):
            assert not place.locked()
            await place.acquire()
        assert place.locked() and large_upload() is place

    asyncio.run(check())
