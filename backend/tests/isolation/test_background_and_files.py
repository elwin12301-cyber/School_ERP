"""Story 2: jobs, files and logs stay with their customer (FR-007)."""

import json
import logging

import pytest
from sqlalchemy import text

from erp.adapters import storage
from erp.core import jobs
from erp.core.errors import AppError
from erp.core.logging import JsonFormatter
from erp.core.tenancy import tenant_transaction


def test_a_job_sees_only_its_own_organization(world, monkeypatch):
    a, b = world.org(), world.org()
    seen = []

    def handler(db, _payload):
        seen.append(set(db.execute(text("SELECT organization_id FROM schools")).scalars()))

    monkeypatch.setitem(jobs._handlers, "probe", handler)
    for org in (a, b):
        with tenant_transaction(org.id) as db:
            jobs.enqueue(db, "probe", {})
    world.work()
    assert sorted(seen, key=str) == sorted([{a.id}, {b.id}], key=str)


def test_a_job_with_another_customers_user_does_nothing(world):
    a, b = world.org(), world.org()
    victim = b.person("teacher", 0)
    with tenant_transaction(a.id) as db:
        jobs.enqueue(db, "send_password_reset", {"user_id": str(victim.id)})
    world.work()
    assert world.mailbox == []


def test_repeated_keys_run_once(world):
    org = world.org()
    with tenant_transaction(org.id) as db:
        for _ in range(3):
            jobs.enqueue(db, "cleanup", {}, key="same")
        assert db.execute(text("SELECT count(*) FROM jobs")).scalar() == 1


def test_files_cannot_be_read_by_another_organization(world):
    a, b = world.org(), world.org()
    key = storage.save(a.id, "logo", "webp", b"data")
    assert storage.read(a.id, key) == b"data"
    for bad in (key, f"{b.id}/../{key}", "../../etc/passwd", "/etc/passwd"):
        with pytest.raises(AppError):
            storage.read(b.id, bad)


def test_log_lines_name_the_organization_and_omit_values(world, monkeypatch):
    org = world.org()
    person = org.person("teacher", 0)
    lines = []

    class Collect(logging.Handler):
        def emit(self, record):
            lines.append(JsonFormatter().format(record))

    collector = Collect()
    logger = logging.getLogger("erp.jobs")
    logger.addHandler(collector)
    previous = logger.level
    logger.setLevel(logging.DEBUG)

    def fail(_db, _payload):
        raise ValueError(f"private {person.email}")

    monkeypatch.setitem(jobs._handlers, "probe", fail)
    with tenant_transaction(org.id) as db:
        jobs.enqueue(db, "probe", {})
    world.work()
    logger.removeHandler(collector)
    logger.setLevel(previous)
    entry = json.loads(lines[-1])
    assert entry["organization_id"] == str(org.id) and entry["error"] == "ValueError"
    assert "private" not in lines[-1]
