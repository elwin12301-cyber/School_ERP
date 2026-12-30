"""Expired security data is removed on schedule."""

from datetime import timedelta

from sqlalchemy import text

from erp.core import jobs
from erp.core.tenancy import tenant_transaction
from erp.modules.identity.cleanup import cleanup
from tests.factories import PASSWORD


def test_old_records_go_and_recent_ones_stay(world):
    org = world.org()
    person = org.person("teacher", 0)
    body = {"identifier": person.username, "password": PASSWORD}
    org.browser().post("/auth/sign-in", json=body)
    org.browser().post("/auth/password/forgot", json={"identifier": person.username})
    world.work()
    counts = lambda db: [  # noqa: E731
        db.execute(text(f"SELECT count(*) FROM {t}")).scalar()
        for t in ("sessions", "sign_in_attempts", "user_tokens", "known_devices")
    ]
    with tenant_transaction(org.id) as db:
        before = counts(db)
        cleanup(db, {})
        assert counts(db) == before and all(before)
        old = {"d": timedelta(days=400)}
        db.execute(text("UPDATE sessions SET expires_at = expires_at - :d"), old)
        db.execute(text("UPDATE user_tokens SET expires_at = expires_at - :d"), old)
        cleanup(db, {})
        after = counts(db)
        assert after[0] == after[2] == 0 and after[1] == before[1]
        assert db.execute(text("SELECT count(*) FROM audit_events")).scalar()


def test_cleanup_is_queued_once_a_day(world):
    org = world.org()
    person = org.person("teacher", 0)
    for _ in range(3):
        body = {"identifier": person.username, "password": PASSWORD}
        org.browser().post("/auth/sign-in", json=body)
    with tenant_transaction(org.id) as db:
        kinds = [j.kind for j in db.query(jobs.Job)]
    assert kinds.count("cleanup") == 1
