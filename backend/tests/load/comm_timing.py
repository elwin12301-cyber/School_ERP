"""Times a notice and an alert to 2,000 guardians (SC-002).

The emails go to the local mail server, which accepts at once, so these times are the system's own,
with one worker.

Run: docker compose exec api python -m tests.load.comm_timing
Uses the test database, never the development one.
"""

import tests.conftest  # noqa: F401  isort: skip  chooses the test database

import time

from sqlalchemy import create_engine, text

from erp import cli
from erp.core.settings import get_settings
from erp.core.tenancy import tenant_transaction
from erp.main import create_app
from erp.modules.students import models as st
from tests.comm_api import day, turned_on
from tests.factories import Mailbox, World
from tests.load.attendance_timing import STUDENTS

GUARDIANS = 2_000


def families(org, admin) -> None:
    """One section of invented students, each with a guardian who has an email address."""
    values = {
        "org": org.id, "school": admin.school_id, "size": GUARDIANS - 1, "year": admin.year_["id"],
        "first": day(-30), "last": day(200),
    }  # fmt: skip
    common = {"organization_id": org.id}
    with tenant_transaction(org.id) as db:
        db.execute(text(STUDENTS), values)
        query = text("SELECT id FROM students WHERE search_name LIKE 'invented %'")
        for n, student in enumerate(db.scalars(query).all()):
            name = f"Parent {n}"
            person = st.Guardian(
                **common,
                full_name=name,
                search_name=name.lower(),
                phone="+919000043210",
                email=f"parent{n}@example.com",
            )
            db.add(person)
            db.flush()
            db.add(
                st.GuardianLink(
                    **common,
                    student_id=student,
                    guardian_id=person.id,
                    relationship="mother",
                    is_main=True,
                    is_emergency=True,
                )
            )
    with create_engine(get_settings().database_url("owner")).begin() as owner:
        owner.execute(text("ANALYZE"))


def main() -> None:
    cli.migrate()
    world = World(create_app(), Mailbox())
    world.work()
    org, admin = turned_on(world)
    families(org, admin)
    print(GUARDIANS, "guardians ready")

    def timed(name, work):
        begin = time.perf_counter()
        answer = work()
        print(f"{name:32} {time.perf_counter() - begin:8.2f} s")
        return answer

    def left() -> int:
        with tenant_transaction(org.id) as db:
            query = text("SELECT count(*) FROM comm_deliveries WHERE status = 'sent'")
            return db.scalar(query)

    for kind, limit in (("circular", 600), ("alert", 120)):
        before = left()
        row = timed(f"{kind}: write", lambda k=kind: admin.write(admin.a, kind=k))
        timed(f"{kind}: send (the screen waits)", lambda r=row: admin.act(r, "send"))
        begin = time.perf_counter()
        world.work()
        took = time.perf_counter() - begin
        sent = left() - before
        print(f"{kind}: {sent} emails left in {took:.1f} s, the limit is {limit} s")
        assert sent >= GUARDIANS and took < limit
        timed(f"{kind}: who was told", lambda r=row: admin.reached(r))
    timed("list of circulars", lambda: admin.get(f"{admin.base}/circulars"))
    world.close()


if __name__ == "__main__":
    main()
