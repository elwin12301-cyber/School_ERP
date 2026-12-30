"""Two simultaneous removals must not leave an organization without an administrator (FR-031)."""

from concurrent.futures import ThreadPoolExecutor


def test_simultaneous_removals_leave_one(world):
    for _ in range(3):
        org = world.org()
        a, b = (org.person("organization_administrator") for _ in range(2))
        with ThreadPoolExecutor(2) as pool:
            results = list(
                pool.map(
                    lambda pair: pair[0].browser.post(f"/users/{pair[1].id}/deactivate"),
                    [(a, b), (b, a)],
                )
            )
        statuses = sorted(r.status_code for r in results)
        # The loser is refused because it would be the last, or because it was just deactivated.
        assert statuses[0] == 200 and statuses[1] in (401, 409), statuses


def test_the_only_administrator_cannot_be_removed(world):
    org = world.org()
    only = org.person("organization_administrator")
    helper = org.person(org.custom_role("user.view", "role.assign", "user.manage"))
    assert helper.browser.post(f"/users/{only.id}/deactivate").status_code == 403
    assert only.browser.post(f"/users/{only.id}/deactivate").status_code == 403
    other = org.person("organization_administrator", status="active")
    assert other.browser.post(f"/users/{only.id}/deactivate").status_code == 200
    assert other.browser.post(f"/users/{other.id}/deactivate").json()["code"] == "not_on_yourself"
