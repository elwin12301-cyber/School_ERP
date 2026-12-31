"""Times the start of a school day and a year of 1.1 million invented marks (SC-004, R2).

Run: docker compose exec api python -m tests.load.attendance_timing
Uses the test database, never the development one.
"""

import tests.conftest  # noqa: F401  isort: skip  chooses the test database

import statistics
import time
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import create_engine, text

from erp import cli
from erp.core.settings import get_settings
from erp.core.tenancy import tenant_transaction
from erp.main import create_app
from erp.modules.students import import_jobs
from tests.attendance_api import Attendance
from tests.factories import Mailbox, World
from tests.student_api import day

SECTIONS, SIZE, DAYS = 125, 40, 220

STUDENTS = """
WITH base AS (
  SELECT s.id AS section_id, s.year_class_id, s.campus_id, s.school_id, n,
         gen_random_uuid() AS student, gen_random_uuid() AS admission
  FROM sections s CROSS JOIN generate_series(1, :size) n WHERE s.school_id = :school
), a AS (
  INSERT INTO students (id, organization_id, full_name, search_name, born_on, gender)
  SELECT student, :org, 'Invented ' || n, 'invented ' || n, '2015-01-01', 'other' FROM base
), b AS (
  INSERT INTO admissions (id, organization_id, student_id, school_id, campus_id, number,
    number_key, joined_on, latest, latest_in_school)
  SELECT admission, :org, student, school_id, campus_id, admission, admission, :first, true, true
  FROM base
)
INSERT INTO enrolments (id, organization_id, student_id, admission_id, school_id, year_id,
  year_class_id, section_id, starts_on, ends_on, roll_number)
SELECT gen_random_uuid(), :org, student, admission, school_id, :year, year_class_id, section_id,
  :first, :last, n FROM base
"""
REGISTERS = """
INSERT INTO registers (id, organization_id, school_id, campus_id, year_id, year_class_id,
  section_id, "on", marked_by, marked_at, marked_later)
SELECT gen_random_uuid(), :org, school_id, campus_id, :year, year_class_id, id,
  CAST(:first AS date) + n, :user, now(), false
FROM sections CROSS JOIN generate_series(0, :days - 1) n WHERE school_id = :school
"""
MARKS = """
INSERT INTO marks (organization_id, register_id, student_id, status)
SELECT :org, r.id, e.student_id,
  CASE WHEN random() < 0.12 THEN 'absent' WHEN random() < 0.05 THEN 'half_day'
       ELSE 'present' END
FROM registers r JOIN enrolments e ON e.section_id = r.section_id
"""


def main() -> None:
    cli.migrate()
    world = World(create_app(), Mailbox())
    world.work()
    org = world.org()
    admin = Attendance(org, org.person("school_administrator", 0))
    first = day(-DAYS - 5)
    admin.year_ = admin.make_current(admin.year("This year", first, day(60)))
    admin.board()
    classes = admin.classes(*(f"Class {i}" for i in range(5)))
    sections = [
        s
        for item in classes
        for s in admin.sections(admin.year_, item, *(f"S{i}" for i in range(SECTIONS // 5)))
    ]
    admin.a = sections[0]
    values = {
        "org": org.id,
        "school": admin.school_id,
        "year": admin.year_["id"],
        "user": admin.person.id,
        "size": SIZE,
        "days": DAYS,
        "first": first,
        "last": day(60),
    }
    with tenant_transaction(org.id) as db:
        for statement in (STUDENTS, REGISTERS, MARKS):
            db.execute(text(statement), values)
        import_jobs.refresh_statistics(db, {})
        print("marks:", db.scalar(text("SELECT count(*) FROM marks")))

    # Marks arrive day by day in real use, so PostgreSQL has current statistics by itself.
    with create_engine(get_settings().database_url("owner")).begin() as owner:
        owner.execute(text("ANALYZE registers, marks"))

    def timed(name, work, rounds=10):
        times = []
        for _ in range(rounds):
            start = time.perf_counter()
            work()
            times.append(time.perf_counter() - start)
        print(f"{name:32} median {statistics.median(times):.3f} s, slowest {max(times):.3f} s")

    campus = f"/campuses/{admin.campuses[0]}"
    low = f"{campus}/low-attendance?year_id={admin.year_['id']}"
    admin.limit(0, 75)
    timed("open a register", admin.register)
    timed("month of a section", lambda: admin.month(-40))
    timed("today, 125 sections", lambda: admin.get(f"{campus}/attendance"))
    timed("absences of an earlier day", lambda: admin.get(f"{campus}/absences?on={day(-10)}"), 5)
    timed("low attendance, one class", lambda: admin.get(f"{low}&class_id={classes[0]['id']}"), 5)
    timed("low attendance, whole campus", lambda: admin.get(low), 5)
    student = admin.register()["students"][0]["student_id"]
    year = f"/students/{student}/attendance?year_id={admin.year_['id']}"
    timed("one student, one year", lambda: admin.get(year))

    # Every section of the school is marked at once, by ten people at a time.
    bodies = [(admin.url(section=s), admin.marks(section=s)) for s in sections]

    def save(item):
        start = time.perf_counter()
        answer = admin.browser.put(item[0], json=item[1])
        assert answer.status_code == 200, answer.text
        return time.perf_counter() - start

    start = time.perf_counter()
    with ThreadPoolExecutor(10) as pool:
        times = sorted(pool.map(save, bodies))
    total = time.perf_counter() - start
    slow = times[int(SECTIONS * 0.95)]
    print(f"{SECTIONS} registers saved in {total:.1f} s, 95% within {slow:.3f} s")
    world.close()


if __name__ == "__main__":
    main()
