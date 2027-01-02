"""Times the staff and payroll screens for a school with 500 staff (SC-002, SC-007).

Run: docker compose exec api python -m tests.load.hr_timing
Uses the test database, never the development one.
"""

import tests.conftest  # noqa: F401  isort: skip  chooses the test database

import statistics
import time

from sqlalchemy import create_engine, text

from erp import cli
from erp.core.settings import get_settings
from erp.core.tenancy import tenant_transaction
from erp.main import create_app
from tests.factories import Mailbox, World
from tests.integration.test_hr_payroll import Payroll

STAFF, LOOKS = 500, 20

# Copies of one real person and their salary.
PEOPLE = """
INSERT INTO staff
SELECT (jsonb_populate_record(s, jsonb_build_object(
  'id', gen_random_uuid(), 'employee_number', 'L-' || n, 'full_name', 'Person ' || n,
  'search_name', 'person ' || n, 'user_id', NULL))).*
FROM staff s, generate_series(1, :count) n WHERE s.id = :id
"""
PAY = """
INSERT INTO salaries
SELECT (jsonb_populate_record(p, jsonb_build_object('id', gen_random_uuid(), 'staff_id', s.id))).*
FROM salaries p, staff s WHERE p.staff_id = :id AND s.employee_number LIKE 'L-%'
"""


def main() -> None:
    cli.migrate()
    world = World(create_app(), Mailbox())
    world.work()
    p = Payroll(world)
    p.salary(p.driver, 30_000)
    p.salary(p.anita, 25_000)
    with tenant_transaction(p.org.id) as db:
        db.execute(text(PEOPLE), {"count": STAFF - 2, "id": p.driver["id"]})
        db.execute(text(PAY), {"id": p.driver["id"]})
    with create_engine(get_settings().database_url("owner")).begin() as owner:
        owner.execute(text("ANALYZE"))
    print(STAFF, "staff ready")

    def timed(ask, path, **more):
        begin = time.perf_counter()
        answer = ask(path, **more)
        took = time.perf_counter() - begin
        assert answer.status_code == 200, (path, answer.status_code, answer.text[:300])
        return took, answer

    p.close()
    p.rates()
    took, answer = timed(p.accountant.post, f"{p.base}/payroll", json={"month": p.month})
    month = answer.json()["month"]
    assert len(answer.json()["slips"]) == STAFF
    print(f"{'prepare the month':20} {took:.3f} s")

    screens = {
        "staff list": (p.admin, f"{p.base}/staff"),
        "search": (p.admin, f"{p.base}/staff?q=person+19"),
        "one record": (p.admin, f"/hr/staff/{p.driver['id']}"),
        "leaving": (p.admin, f"/hr/staff/{p.driver['id']}/leaving"),
        "day register": (p.admin, f"{p.base}/days/{p.month}-15?campus_id={p.driver['campus_id']}"),
        "month attendance": (
            p.admin,
            f"{p.base}/months/{p.month}?campus_id={p.driver['campus_id']}",
        ),
        "pay people": (p.accountant, f"{p.base}/payroll-staff"),
        "payroll month": (p.accountant, f"/hr/payroll/{month['id']}"),
        "report": (p.admin, f"{p.base}/report"),
        "download the list": (p.admin, f"{p.base}/export"),
    }
    for name, (browser, path) in screens.items():
        some = [timed(browser.get, path)[0] for _ in range(LOOKS)]
        slow = statistics.quantiles(some, n=20)[-1]
        print(f"{name:20} median {statistics.median(some):.3f} s, 95% within {slow:.3f} s")
    world.close()


if __name__ == "__main__":
    main()
