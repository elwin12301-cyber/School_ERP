"""Times the portal with 5,000 invented students on the day of results (SC-007, R17).

1,000 guardians, each on their own device, open the portal and look at everything of their child.
Every fourth one saves the report card. They come as fast as they are answered, which is faster
than the ten minutes of SC-007.

Run: docker compose exec api python -m tests.load.portal_timing
Uses the test database, never the development one.
"""

import tests.conftest  # noqa: F401  isort: skip  chooses the test database

import statistics
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import create_engine, text

from erp import cli
from erp.core import clock
from erp.core.settings import get_settings
from erp.core.tenancy import tenant_transaction
from erp.main import create_app
from erp.modules.identity import accounts, sessions
from erp.modules.organizations import public as organizations
from erp.modules.portal import models as po
from erp.modules.students import import_jobs
from erp.modules.students import models as st
from tests.exam_api import BANDS, Exams
from tests.factories import Browser, Mailbox, World
from tests.fee_api import Fees
from tests.load.attendance_timing import MARKS, REGISTERS, STUDENTS
from tests.load.exam_timing import CARDS, PUBLICATIONS, SHEETS, WHO
from tests.load.exam_timing import MARKS as EXAM_MARKS
from tests.load.fee_timing import ACCOUNTS, INSTALMENTS, PLAN
from tests.portal_api import Portal
from tests.student_api import day

SECTIONS, SIZE, GUARDIANS, AT_ONCE, DAYS = 125, 40, 1_000, 8, 100
SUBJECTS = ("Maths", "Science", "English", "Tamil", "History", "Geography")


def school(org):
    """One year with attendance, fees and published results for every student."""
    admin = Exams(org, org.person("organization_administrator"))
    first, last = day(-DAYS - 5), day(200)
    admin.year_ = admin.make_current(admin.year("This year", first, last))
    admin.board()
    classes = admin.classes(*(f"Class {i}" for i in range(5)))
    subjects = admin.subjects(*SUBJECTS)
    admin.scale = admin.grading("Main", BANDS)
    admin.area_scale = admin.grading("Areas", [("Good", 0), ("Fair", 0)], "co_scholastic")
    url = f"/schools/{admin.school_id}/co-scholastic-areas"
    admin.area = admin.call("POST", url, {"name": "Discipline"}, 201)
    exam = admin.half = admin.annual = admin.exam("Half-yearly", -30, -20)
    sections = []
    for item in classes:
        admin.item = item
        found = admin.teach(admin.year_, item, *subjects)["subjects"]
        admin.subject = {s["name"]: s["id"] for s in found}
        names = (f"S{i}" for i in range(SECTIONS // 5))
        sections += admin.sections(admin.year_, item, *names)
        body = admin.plan_body()
        body["exams"] = [{**body["exams"][0], "exam_id": exam["id"], "weight": 100}]
        admin.call("PUT", admin.plan_url, body)
    fees = Fees(org, admin.person)
    for name in ("Tuition", "Activities"):
        fees.head(name)
    values = {
        "org": org.id, "school": admin.school_id, "user": admin.person.id, "size": SIZE,
        "year": admin.year_["id"], "first": first, "last": last, "days": DAYS, "start": first,
        "parts": 4, "latest": True, "above": 0, "upto": SECTIONS * SIZE,
    }  # fmt: skip

    def run(*statements, **more):
        with tenant_transaction(org.id) as db:
            db.execute(text("SET LOCAL enable_nestloop = off"))
            for statement in statements:
                db.execute(text(statement), values | more)
            import_jobs.refresh_statistics(db, {})
        with create_engine(get_settings().database_url("owner")).begin() as owner:
            owner.execute(text("ANALYZE"))

    run(STUDENTS)
    run(REGISTERS, MARKS, INSTALMENTS, PLAN, SHEETS)
    run(ACCOUNTS, EXAM_MARKS)
    admin.publish(exam, section=sections[0])
    with tenant_transaction(org.id) as db:
        done = db.scalar(text("SELECT id FROM publications"))
    # The pattern for the other sections. No exam is left out.
    run(PUBLICATIONS, last="00000000-0000-0000-0000-000000000000")
    run(CARDS, first=done)
    assert WHO in CARDS
    return admin, exam


def guardians(org, admin):
    """Guardians with a session each, as after signing in."""
    Portal(org, admin.person).notice()
    common, now = {"organization_id": org.id}, clock.now()
    found = []
    with tenant_transaction(org.id) as db:
        notice = db.scalar(text("SELECT id FROM portal_notices"))
        every = text("SELECT id FROM students ORDER BY id LIMIT :n")
        for n, student in enumerate(db.scalars(every, {"n": GUARDIANS}).all()):
            name = f"Parent {n}"
            person = st.Guardian(**common, full_name=name, search_name=name, phone="+919000012345")
            db.add(person)
            user = accounts.create(db, name, f"family.{n}", None, kind="guardian")
            user.status = "active"
            db.flush()
            pair = {"student_id": student, "guardian_id": person.id}
            kind = {"relationship": "mother", "is_main": True, "is_emergency": False}
            given = {"user_id": user.id, "fees": True, "given_by": admin.person.id, "given_at": now}
            db.add_all(
                [
                    st.GuardianLink(**common, **pair, **kind),
                    po.PortalAccess(**common, **pair, **given),
                    po.NoticeReading(**common, notice_id=notice, user_id=user.id),
                ]
            )
            token = sessions.create(
                db, user.id, organizations.current(db), stage="full", method="password",
                ip="testclient", user_agent="Firefox Android",
            )  # fmt: skip
            found.append((student, token))
    with create_engine(get_settings().database_url("owner")).begin() as owner:
        owner.execute(text("ANALYZE"))
    return found


def main() -> None:
    cli.migrate()
    world = World(create_app(), Mailbox())
    world.work()
    org = world.org()
    admin, _ = school(org)
    families = guardians(org, admin)
    print(len(families), "guardians ready")
    times, local, lock = defaultdict(list), threading.local(), threading.Lock()

    def visit(given):
        n, (student, token) = given
        if not hasattr(local, "browser"):
            local.browser = Browser(world.app, org.slug)
        child = f"/family/children/{student}"
        pages = {
            "children": "/family",
            "overview": child,
            "attendance": f"{child}/attendance",
            "results": f"{child}/results",
            "exams": f"{child}/exam-papers",
            "fees": f"{child}/fees",
            "leave": f"{child}/leave-requests",
        }

        def timed(name, path):
            begin = time.perf_counter()
            answer = local.browser.get(path, headers={"Cookie": f"session={token}"})
            took = time.perf_counter() - begin
            assert answer.status_code == 200, (path, answer.text)
            with lock:
                times[name].append(took)
            return answer

        for name, path in pages.items():
            answer = timed(name, path)
            if name == "results":
                (result,) = answer.json()
                card = f"{child}/results/{result['report_card_id']}"
                timed("report card", card)
                if n % 4 == 0:
                    timed("report card as PDF", f"{card}/file")

    begin = time.perf_counter()
    with ThreadPoolExecutor(AT_ONCE) as pool:
        list(pool.map(visit, enumerate(families)))
    took = time.perf_counter() - begin
    everything = [t for some in times.values() for t in some]
    print(f"{len(everything)} requests in {took:.0f} s, {len(everything) / took:.0f} each second")
    for name, some in [*times.items(), ("everything", everything)]:
        slow = statistics.quantiles(some, n=20)[-1]
        print(f"{name:20} median {statistics.median(some):.3f} s, 95% within {slow:.3f} s")
    world.close()


if __name__ == "__main__":
    main()
