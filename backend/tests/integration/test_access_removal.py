"""Access ends on the next request, well inside one minute (FR-032, SC-005)."""

import time as real_time


def test_all_three_ways_of_losing_access(world):
    org = world.org()
    owner = org.person("organization_administrator")
    platform = world.platform_admin().browser
    a, b, c = (org.person("teacher", 0) for _ in range(3))
    assignment = a.browser.get("/me").json()["assignments"][0]["id"]
    cases = [
        (a, "/schools", lambda: owner.browser.delete(f"/users/{a.id}/assignments/{assignment}")),
        (b, "/me", lambda: owner.browser.post(f"/users/{b.id}/deactivate")),
        (
            c,
            "/me",
            lambda: platform.post(
                f"/platform/organizations/{org.id}/suspend", json={"reason": "test"}
            ),
        ),
    ]
    for person, url, remove in cases:
        assert person.browser.get(url).status_code == 200
        started = real_time.monotonic()
        assert remove().status_code < 300
        assert person.browser.get(url).status_code in (401, 403)
        assert real_time.monotonic() - started < 60
