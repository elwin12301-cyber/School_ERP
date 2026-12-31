"""Times fees with 5,000 invented students and five years of accounts (SC-002, SC-007, R3).

Run: docker compose exec api python -m tests.load.fee_timing
Uses the test database, never the development one.
"""

import tests.conftest  # noqa: F401  isort: skip  chooses the test database

import itertools
import statistics
import time

from sqlalchemy import create_engine, text

from erp import cli
from erp.core.settings import get_settings
from erp.core.tenancy import tenant_transaction
from erp.main import create_app
from erp.modules.students import import_jobs
from tests.factories import Mailbox, World
from tests.fee_api import Fees
from tests.load.attendance_timing import STUDENTS
from tests.student_api import day

SECTIONS, SIZE, YEARS, PARTS = 125, 40, 5, 10

PLAN = "INSERT INTO fee_plans (organization_id, year_id) VALUES (:org, :year)"
INSTALMENTS = """
INSERT INTO fee_instalments (id, organization_id, school_id, year_id, name, due_on)
SELECT gen_random_uuid(), :org, :school, :year, 'Part ' || n, CAST(:start AS date) + n * 30
FROM generate_series(1, :parts) n
"""
# Every tenth student has a concession. Of the last year, three students in ten paid nothing.
ACCOUNTS = """
WITH who AS (
  SELECT e.student_id, y.class_id, a.campus_id, row_number() OVER (ORDER BY e.student_id) AS n
  FROM enrolments e JOIN admissions a ON a.id = e.admission_id
  JOIN year_classes y ON y.id = e.year_class_id WHERE e.school_id = :school
), charge AS MATERIALIZED (
  SELECT gen_random_uuid() AS id, w.*, h.id AS head, i.id AS part, i.due_on,
         CASE WHEN w.n % 10 = 0 AND h.name = 'Tuition' THEN 50000 ELSE 0 END AS less
  FROM who w CROSS JOIN fee_heads h CROSS JOIN fee_instalments i
  WHERE h.school_id = :school AND i.year_id = :year
    AND w.n > :above AND w.n <= :upto
), payment AS MATERIALIZED (
  SELECT gen_random_uuid() AS id, student_id, campus_id, part, due_on,
         sum(100000 - less) AS amount
  FROM charge WHERE NOT :latest OR n % 10 > 2 GROUP BY student_id, campus_id, part, due_on
), a AS (
  INSERT INTO fee_entries (id, organization_id, school_id, campus_id, student_id, kind, amount,
    "on", fee_head_id, year_id, class_id, instalment_id, due_on, recorded_by)
  SELECT id, :org, :school, campus_id, student_id, 'charge', 100000, due_on, head, :year,
    class_id, part, due_on, :user FROM charge
), b AS (
  INSERT INTO fee_entries (id, organization_id, school_id, campus_id, student_id, kind, amount,
    "on", charge_id, recorded_by)
  SELECT gen_random_uuid(), :org, :school, campus_id, student_id, 'concession', -less, due_on,
    id, :user FROM charge WHERE less > 0
), c AS (
  INSERT INTO fee_entries (id, organization_id, school_id, campus_id, student_id, kind, amount,
    "on", method, collector_id, received_on, recorded_by)
  SELECT id, :org, :school, campus_id, student_id, 'payment', -amount, due_on, 'cash', :user,
    due_on, :user FROM payment
)
INSERT INTO fee_allocations (id, organization_id, school_id, student_id, payment_id, charge_id,
  amount, recorded_by)
SELECT gen_random_uuid(), :org, :school, c.student_id, p.id, c.id, 100000 - c.less, :user
FROM charge c JOIN payment p ON p.student_id = c.student_id AND p.part = c.part
"""


def main() -> None:
    cli.migrate()
    world = World(create_app(), Mailbox())
    world.work()
    org = world.org()
    admin = Fees(org, org.person("school_administrator", 0))
    years = []
    for back in range(YEARS - 1, -1, -1):
        start = -330 - 366 * back
        years.append((admin.year(f"Year {5 - back}", day(start), day(start + 364)), start))
    current, start = years[-1]
    admin.year_ = admin.make_current(current)
    admin.board()
    classes = admin.classes(*(f"Class {i}" for i in range(5)))
    for item in classes:
        admin.sections(admin.year_, item, *(f"S{i}" for i in range(SECTIONS // 5)))
    admin.head("Tuition")
    admin.head("Activities")
    admin.head("Transport")
    base = {
        "org": org.id,
        "school": admin.school_id,
        "user": admin.person.id,
        "year": admin.year_["id"],
    }
    dates = {"first": day(start), "last": day(start + 364), "size": SIZE}
    with tenant_transaction(org.id) as db:
        db.execute(text(STUDENTS), base | dates)
        import_jobs.refresh_statistics(db, {})
        for year, begins in years:
            values = base | {"year": year["id"], "start": day(begins), "parts": PARTS}
            db.execute(text(INSTALMENTS), values)
            db.execute(text(PLAN), values)

    # Entries arrive day by day in real use, so PostgreSQL has current statistics by itself.
    # Here they are needed after the first few, or every check would read all earlier rows.
    def analyze():
        with create_engine(get_settings().database_url("owner")).begin() as owner:
            owner.execute(text("ANALYZE fee_entries, fee_allocations, fee_instalments"))

    # PostgreSQL does this by itself after many new rows, within about a minute.
    def vacuum():
        engine = create_engine(get_settings().database_url("owner"), isolation_level="AUTOCOMMIT")
        with engine.connect() as owner:
            owner.execute(text("VACUUM ANALYZE fee_entries, fee_allocations"))

    everyone = SECTIONS * SIZE
    for year, _ in years:
        latest = year["id"] == admin.year_["id"]
        for above, upto in ((0, 50), (50, everyone)):
            with tenant_transaction(org.id) as db:
                span = {"year": year["id"], "latest": latest, "above": above, "upto": upto}
                # PostgreSQL cannot estimate rows that are made within the statement.
                db.execute(text("SET LOCAL enable_nestloop = off"))
                db.execute(text(ACCOUNTS), base | span)
            analyze()
    vacuum()
    with tenant_transaction(org.id) as db:
        for table in ("fee_entries", "fee_allocations"):
            print(f"{table}:", db.scalar(text(f"SELECT count(*) FROM {table}")))
        child = db.scalar(text("SELECT student_id FROM fee_entries ORDER BY id LIMIT 1"))

    def timed(name, work, rounds=10):
        times = []
        for _ in range(rounds):
            begin = time.perf_counter()
            work()
            times.append(time.perf_counter() - begin)
        print(f"{name:34} median {statistics.median(times):.3f} s, slowest {max(times):.3f} s")

    campus, school = f"/campuses/{admin.campuses[0]}", f"/schools/{admin.school_id}"
    overdue = f"{campus}/overdue-fees"
    admin.kids = {"One": {"id": str(child)}}
    print("students overdue:", len(admin.get(overdue)["students"]))
    timed("one account, five years", lambda: admin.account("One"))
    timed("collect", lambda: admin.pay("One", 100))
    timed("overdue, one class", lambda: admin.get(f"{overdue}?class_id={classes[0]['id']}"))
    timed("overdue, whole campus", lambda: admin.get(overdue))
    for group, back in itertools.product(("day", "fee_head", "class"), (30, 365)):
        url = f"{school}/fee-report?from={day(-back)}&to={day()}&group={group}"
        timed(f"report by {group}, {back} days", lambda url=url: admin.get(url), 5)
    timed("my day", lambda: admin.get(f"{school}/my-fee-day?on={day()}"))

    admin.item = classes[0]
    extra = admin.head("New")
    timed("set the amounts of a class", lambda: admin.plan({extra["id"]: (1000,) * PARTS}), 3)
    timed("check a class of 1,000", lambda: admin.charge(preview=True), 3)
    mismatches = f"{campus}/fee-mismatches?year_id={admin.year_['id']}"
    timed("students to check", lambda: admin.get(mismatches), 3)
    begin = time.perf_counter()
    print("charges:", admin.charge()["charges"], f"in {time.perf_counter() - begin:.1f} s")
    world.close()


if __name__ == "__main__":
    main()
