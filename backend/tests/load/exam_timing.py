"""Times exams with 5,000 invented students and five years of results (SC-004, SC-007, R6).

Run: docker compose exec api python -m tests.load.exam_timing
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
from erp.modules.students import import_jobs
from tests.exam_api import BANDS, Exams
from tests.factories import Mailbox, World
from tests.load.attendance_timing import STUDENTS
from tests.student_api import day

SECTIONS, SIZE, YEARS, EXAMS = 125, 40, 5, 5
SUBJECTS = ("Maths", "Science", "English", "Tamil", "History", "Geography")
TABLES = ("exam_marks", "mark_sheets", "publications", "report_cards")

SHEETS = """
INSERT INTO mark_sheets (id, organization_id, exam_id, year_class_id, section_id,
  class_subject_id, status, submitted_by, submitted_at)
SELECT DISTINCT ON (s.id, p.exam_id, p.class_subject_id) gen_random_uuid(), :org, p.exam_id,
  s.year_class_id, s.id, p.class_subject_id, 'submitted', CAST(:user AS uuid), now()
FROM sections s JOIN exam_parts p ON p.year_class_id = s.year_class_id
"""
# The same students in each year, 40 in each section.
WHO = """
WITH kids AS (
  SELECT student_id, row_number() OVER (ORDER BY section_id, student_id) - 1 AS n FROM enrolments
), places AS (
  SELECT s.id AS section_id, y.year_id,
    row_number() OVER (PARTITION BY y.year_id ORDER BY s.id) - 1 AS n
  FROM sections s JOIN year_classes y ON y.id = s.year_class_id
), who AS MATERIALIZED (
  SELECT p.section_id, k.student_id FROM places p
  JOIN kids k ON k.n / :size = p.n WHERE p.year_id <> :year
  UNION ALL SELECT section_id, student_id FROM enrolments
)
"""
MARKS = f"""
INSERT INTO exam_marks (organization_id, student_id, exam_part_id, exam_id, class_subject_id,
  mark_sheet_id, state, value, entered_by, entered_at)
{WHO}
SELECT :org, w.student_id, p.id, m.exam_id, m.class_subject_id, m.id, 'mark',
  CAST(random() * p.maximum / 100 AS int) * 100, :user, now()
FROM mark_sheets m JOIN exam_parts p ON p.exam_id = m.exam_id
  AND p.class_subject_id = m.class_subject_id
JOIN who w ON w.section_id = m.section_id
"""
# One real publication is the pattern for all others, except the last exam of this year.
PUBLICATIONS = """
INSERT INTO publications (id, organization_id, school_id, campus_id, year_id, year_class_id,
  section_id, kind, period_id, exam_id, period_name, exam_ids, scale_ids, rules, published_by)
SELECT gen_random_uuid(), :org, b.school_id, b.campus_id, y.year_id, y.id, s.id, 'exam', e.id,
  e.id, e.name, ARRAY[e.id], b.scale_ids, b.rules, b.published_by
FROM sections s JOIN year_classes y ON y.id = s.year_class_id
JOIN exams e ON e.year_id = y.year_id CROSS JOIN publications b
WHERE e.id <> :last AND (s.id, e.id) <> (b.section_id, b.exam_id)
"""
CARDS = f"""
INSERT INTO report_cards (id, organization_id, publication_id, student_id, kind, period_id,
  revision, content)
{WHO}
SELECT gen_random_uuid(), :org, p.id, w.student_id, 'exam', p.period_id, 1, c.content
FROM publications p JOIN who w ON w.section_id = p.section_id
CROSS JOIN (SELECT content FROM report_cards LIMIT 1) c
WHERE p.id <> :first
"""


def main() -> None:
    cli.migrate()
    world = World(create_app(), Mailbox())
    world.work()
    org = world.org()
    admin = Exams(org, org.person("organization_administrator"))
    years = []
    for back in range(YEARS - 1, -1, -1):
        start = -330 - 366 * back
        years.append((admin.year(f"Year {YEARS - back}", day(start), day(start + 364)), start))
    current, start = years.pop()
    current = admin.make_current(current)
    admin.board()
    classes = admin.classes(*(f"Class {i}" for i in range(5)))
    subjects = admin.subjects(*SUBJECTS)
    scale = admin.grading("Main", BANDS)
    admin.area_scale = admin.grading("Areas", [("Good", 0), ("Fair", 0)], "co_scholastic")
    url = f"/schools/{admin.school_id}/co-scholastic-areas"
    admin.area = admin.call("POST", url, {"name": "Discipline"}, 201)
    admin.scale = scale
    base = {"org": org.id, "school": admin.school_id, "user": admin.person.id, "size": SIZE}

    def prepare(year, begins):
        """Sections, exams and plans of one year."""
        admin.year_ = year
        exams = [admin.exam(f"Exam {n}", begins + 60 * n, begins + 60 * n + 5) for n in range(1, 6)]
        made = []
        for item in classes:
            admin.item = item
            found = admin.teach(year, item, *subjects)["subjects"]
            admin.subject = {s["name"]: s["id"] for s in found}
            made += admin.sections(year, item, *(f"S{i}" for i in range(SECTIONS // 5)))
            admin.half = admin.annual = exams[0]  # replaced below
            body = admin.plan_body()
            pattern = body["exams"][0]
            body["exams"] = [{**pattern, "exam_id": e["id"], "weight": 20} for e in exams]
            admin.call("PUT", admin.plan_url, body)
        return exams, made

    exams, sections = prepare(current, start)
    with tenant_transaction(org.id) as db:
        dates = {"year": current["id"], "first": day(start), "last": day(start + 364)}
        db.execute(text(STUDENTS), base | dates)
        import_jobs.refresh_statistics(db, {})
    for year, begins in years:
        prepare(year, begins)
    admin.year_ = current

    def vacuum():
        engine = create_engine(get_settings().database_url("owner"), isolation_level="AUTOCOMMIT")
        with engine.connect() as owner:
            owner.execute(text(f"VACUUM ANALYZE {', '.join(TABLES)}, exam_parts, sections"))

    # Everything of five years, as if it had been entered bit by bit.
    with tenant_transaction(org.id) as db:
        db.execute(text(SHEETS), base)
        db.execute(text("SET LOCAL enable_nestloop = off"))
        db.execute(text(MARKS), base | {"year": current["id"]})
    vacuum()
    admin.publish(exams[0], section=sections[0])
    with tenant_transaction(org.id) as db:
        first = db.scalar(text("SELECT id FROM publications"))
        db.execute(text(PUBLICATIONS), base | {"last": exams[-1]["id"]})
        db.execute(text(CARDS), base | {"first": first, "year": current["id"]})
    vacuum()
    with create_engine(get_settings().database_url("owner")).connect() as owner:
        for table in TABLES:
            size = text("SELECT pg_total_relation_size(CAST(:t AS regclass)) / 1048576")
            count = owner.scalar(text(f"SELECT reltuples FROM pg_class WHERE relname = '{table}'"))
            print(f"{table:14} {count:>10,.0f} rows {owner.scalar(size, {'t': table}):>6} MB")

    def timed(name, work, rounds=10):
        times = []
        for n in range(rounds):
            begin = time.perf_counter()
            work(n)
            times.append(time.perf_counter() - begin)
        print(f"{name:34} median {statistics.median(times):.3f} s, slowest {max(times):.3f} s")

    last, one = exams[-1], sections[1]
    admin.item = classes[0]
    found = admin.get(f"/academic-years/{current['id']}/classes")
    admin.subject = {s["name"]: s["id"] for s in found[0]["subjects"]}
    teacher = Exams(org, org.person("teacher", 0))
    for name in SUBJECTS[:2]:
        for section in sections[:4]:
            subject = {"id": admin.subject[name]}
            admin.assign(section, teacher.person, day(-200), subject)
    child = admin.cards(exams[0], section=one)
    student = next(iter(child.values()))["student_id"]
    where = f"/sections/{one['id']}"
    timed("the teacher's sheets", lambda _: teacher.get("/my-mark-sheets"))
    timed("open a mark sheet", lambda _: admin.sheet("Maths", last, one))
    progress = f"/campuses/{admin.campuses[0]}/exam-progress?exam_id={last['id']}"
    timed("progress, whole campus", lambda _: admin.get(progress))
    timed("check an exam of a section", lambda _: admin.preview(last, section=one))
    timed("check a whole year", lambda _: admin.preview(current, "year", one))
    timed("publish an exam", lambda n: admin.publish(last, section=sections[n + 2]))
    timed("publish a year", lambda n: admin.publish(current, "year", sections[n + 2]), 5)
    timed("40 report cards", lambda n: admin.cards(exams[1], section=sections[n]))
    timed("result sheet", lambda _: admin.get(f"{where}/results{admin.period(exams[1])}"))
    timed("report cards of one student", lambda _: admin.get(f"/students/{student}/report-cards"))

    # Enter a sheet of 40: sent back, changed and submitted again.
    url = admin.url("Maths", last, one)

    def enter(n):
        version = admin.get(url)["version"]
        admin.call("POST", f"{url}/return", {"version": version, "note": "Again"})
        sheet = admin.get(url)
        rows = [
            {
                "student_id": s["student_id"],
                "version": s["version"],
                "marks": [
                    {"part_id": p["id"], "state": "mark", "value": 100 * (n + 1)}
                    for p in sheet["parts"]
                ],
            }
            for s in sheet["students"]
        ]
        begin = time.perf_counter()
        saved = admin.call("PUT", url, {"students": rows})
        saving.append(time.perf_counter() - begin)
        assert not saved["problems"]
        admin.call("POST", f"{url}/submit", {"version": saved["sheet"]["version"]})

    saving: list[float] = []
    timed("return, change 40 and submit", enter, 5)
    print(f"{'of which saving':34} median {statistics.median(saving):.3f} s")
    begin = time.perf_counter()
    for section in sections[20:45]:
        admin.publish(last, section=section)
        admin.cards(last, section=section)
    print(f"1,000 report cards, published and read, in {time.perf_counter() - begin:.1f} s")
    world.close()


if __name__ == "__main__":
    main()
