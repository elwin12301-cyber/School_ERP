"""Story 1: settings, schools, campuses and logos (FR-005)."""

import io

import pytest
from PIL import Image

from erp.adapters import malware
from erp.core.errors import AppError

EICAR = rb"X5O!P%@AP[4\PZX54(P^)7CC)7}$" + rb"EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"


@pytest.fixture
def org(world):
    return world.org()


@pytest.fixture
def admin(org):
    return org.person("organization_administrator").browser


def png(size=(40, 20)) -> bytes:
    output = io.BytesIO()
    Image.new("RGB", size, "navy").save(output, "PNG")
    return output.getvalue()


def upload(browser, data: bytes, name="logo.png"):
    return browser.put("/organization/logo", files={"file": (name, data, "image/png")})


def test_settings(org, admin):
    changed = admin.patch(
        "/organization",
        json={"name": "Renamed", "idle_minutes": 20, "google_domains": ["Example.COM"]},
    ).json()
    assert (changed["name"], changed["idle_minutes"]) == ("Renamed", 20)
    assert changed["google_domains"] == ["example.com"]
    event = org.events("organization.updated")[-1]
    assert event.old_values["idle_minutes"] == 60 and event.new_values["idle_minutes"] == 20
    for bad in (
        {"idle_minutes": 61},
        {"max_session_minutes": 721},
        {"time_zone": "Mars/Base"},
        {"status": "suspended"},
        {"slug": "other"},
        {"google_domains": ["not a domain"]},
    ):
        assert admin.patch("/organization", json=bad).status_code == 422, bad


def test_a_new_school_can_be_used_immediately(org, admin):
    school = admin.post("/schools", json={"name": "Third", "campus_name": "Hill"}).json()
    campus = school["campuses"][0]
    second = admin.post(f"/schools/{school['id']}/campuses", json={"name": "Lake"})
    assert second.status_code == 201
    body = {
        "full_name": "T",
        "username": "third.teacher",
        "assignments": [
            {
                "role_id": str(org.role("teacher")),
                "scope_type": "campus",
                "school_id": school["id"],
                "campus_id": campus["id"],
            }
        ],
    }
    assert admin.post("/users", json=body).status_code == 201
    assert admin.post("/schools", json={"name": "Third", "campus_name": "x"}).status_code == 409


def test_deactivating_places(org, admin):
    school = org.schools[0]
    teacher = org.person("teacher", 0, 0)
    first, second = school.campuses
    url = "/campuses/{}"
    assert admin.patch(url.format(first), json={"status": "inactive"}).status_code == 200
    assert teacher.browser.get("/schools").status_code == 403
    last = admin.patch(url.format(second), json={"status": "inactive"})
    assert last.json()["code"] == "last_active_campus"
    assert admin.patch(url.format(first), json={"status": "active"}).status_code == 200
    assert teacher.browser.get("/schools").status_code == 200
    closed = admin.patch(f"/schools/{school.id}", json={"status": "inactive"})
    assert closed.json()["status"] == "inactive"
    assert teacher.browser.get("/schools").status_code == 403


def test_logo_is_cleaned_and_served(org, admin):
    assert org.browser().get("/organization/logo").status_code == 404
    data = png() + b"<script>hidden</script>"
    assert upload(admin, data).json()["logo_url"] == "/api/v1/organization/logo"
    served = org.browser().get("/organization/logo")
    assert served.headers["content-type"] == "image/webp"
    assert b"script" not in served.content
    assert Image.open(io.BytesIO(served.content)).size == (40, 20)
    assert org.browser().get("/auth/context").json()["logo_url"]


def test_unsafe_files_are_refused(admin):
    svg = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
    gif = io.BytesIO()
    Image.new("RGB", (5, 5)).save(gif, "GIF")
    for data, reason in (
        (EICAR, "unsafe"),
        (svg, "not_an_image"),
        (gif.getvalue(), "not_an_image"),
        (b"%PDF-1.7 pretending", "not_an_image"),
        (b"\0" * (1024 * 1024 + 1), "too_large"),
    ):
        response = upload(admin, data)
        assert (response.status_code, response.json()["fields"]) == (422, {"file": reason})


def test_uploads_stop_when_scanning_is_unavailable(admin, monkeypatch):
    def unavailable(_data):
        raise AppError(503, "scanning_unavailable")

    monkeypatch.setattr(malware, "scan", unavailable)
    assert upload(admin, png()).status_code == 503
