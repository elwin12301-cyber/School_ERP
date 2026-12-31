"""Times search, lists and a full import with invented students (SC-004, SC-005, R9, R11).

Run: docker compose exec api python -m tests.load.student_timing
Uses the test database, never the development one.
"""

import tests.conftest  # noqa: F401  isort: skip  chooses the test database

import random
import statistics
import time
from datetime import date, timedelta
from uuid import uuid7

from sqlalchemy import insert

from erp import cli
from erp.core import clock
from erp.core.tenancy import tenant_transaction
from erp.main import create_app
from erp.modules.students import import_jobs
from erp.modules.students import models as st
from tests.factories import Mailbox, World
from tests.integration.test_student_import import HEAD, line
from tests.student_api import Records, day, sheet

PRESENT, FORMER = 5_000, 20_000
FIRST = "Aarav Diya Ishaan Kavya Meera Nila Omar Priya Rohan Sana Tara Vivaan".split()
LAST = "Bose Das Iyer Khan Kumar Nair Patel Rao Reddy Sharma Singh Varma".split()


def fill(org, admin, sections):
    """25,000 students, saved without the API."""
    today, chance = clock.now().date(), random.Random(7)
    base = {"organization_id": org.id}
    rows = {t: [] for t in (st.Student, st.Guardian, st.GuardianLink, st.Admission, st.Enrolment)}
    for i in range(PRESENT + FORMER):
        name = f"{chance.choice(FIRST)} {chance.choice(LAST)} {i}"
        student, guardian, admission = uuid7(), uuid7(), uuid7()
        former = i >= PRESENT
        rows[st.Student].append(
            {**base, "id": student, "full_name": name, "search_name": name.casefold(),
             "born_on": date(2005, 1, 1) + timedelta(days=chance.randrange(4000)),
             "gender": "not_stated"}
        )  # fmt: skip
        rows[st.Guardian].append(
            {**base, "id": guardian, "full_name": f"Parent {i}", "search_name": f"parent {i}",
             "phone": f"+9198{i:08}"}
        )  # fmt: skip
        rows[st.GuardianLink].append(
            {**base, "id": uuid7(), "student_id": student, "guardian_id": guardian,
             "relationship": "mother", "is_main": True, "is_emergency": False}
        )  # fmt: skip
        rows[st.Admission].append(
            {**base, "id": admission, "student_id": student, "school_id": admin.school_id,
             "campus_id": admin.campuses[0], "number": f"T{i}", "number_key": f"t{i}",
             "joined_on": today - timedelta(days=900), "latest": True, "latest_in_school": True,
             "last_day": today - timedelta(days=300) if former else None}
        )  # fmt: skip
        if not former:
            section = sections[i % len(sections)]
            rows[st.Enrolment].append(
                {**base, "id": uuid7(), "student_id": student, "admission_id": admission,
                 "school_id": admin.school_id, **section}
            )  # fmt: skip
    with tenant_transaction(org.id) as db:
        for table, values in rows.items():
            for start in range(0, len(values), 2000):
                db.execute(insert(table), values[start : start + 2000])


def main() -> None:
    cli.migrate()
    world = World(create_app(), Mailbox())
    world.work()
    org = world.org()
    admin = Records(org, org.person("school_administrator", 0))
    year, _, *sections = admin.ready(*(f"S{i}" for i in range(26)))
    from erp.modules.academics.models import Section

    with tenant_transaction(org.id) as db:
        found = [db.get_one(Section, s["id"]) for s in sections]
        places = [
            {"year_id": year["id"], "section_id": s.id, "year_class_id": s.year_class_id,
             "starts_on": day(-90), "ends_on": day(200)}
            for s in found
        ]  # fmt: skip
    fill(org, admin, places)
    with tenant_transaction(org.id) as db:
        import_jobs.refresh_statistics(db, {})  # as the worker does after an import
    teacher = org.person("teacher", 0)
    admin.assign(sections[0], teacher, day(-1))
    keeper = Records(org, org.person("principal", 0, 0))
    own = Records(org, teacher)
    searches = {
        "part of a name": (admin, {"text": "kavya ku"}),
        "rare text": (admin, {"text": "varma 199"}),
        "phone": (admin, {"text": "00012345"}),
        "no match": (admin, {"text": "zzzzzz"}),
        "first page": (admin, {"status": "present"}),
        "one section": (admin, {"section_id": sections[3]["id"]}),
        "principal of one campus": (keeper, {"text": "meera"}),
        "teacher": (own, {"text": "a"} | {"text": "ra"}),
    }
    every = []
    for name, (person, body) in searches.items():
        times = []
        for _ in range(20):
            start = time.perf_counter()
            person.search(**body)
            times.append(time.perf_counter() - start)
        every += times
        print(f"{name:26} median {statistics.median(times):.3f} s, slowest {max(times):.3f} s")
    print(f"95% of searches within {sorted(every)[int(len(every) * 0.95)]:.3f} s")
    start = time.perf_counter()
    admin.get(f"/sections/{sections[0]['id']}/students")
    print(f"section list of 193: {time.perf_counter() - start:.3f} s")

    lines = [line(f"Import {i}", born=date(2015, 1, 1) + timedelta(days=i % 900),
                  phone=f"97{i // 2:08}", _6=f"S{i % 26}") for i in range(5_000)]  # fmt: skip
    data = sheet(HEAD, *lines)
    url = f"/campuses/{admin.campuses[0]}/student-imports"
    row = admin.upload(url, data, year_id=year["id"])
    for step in ("check", "save"):
        start = time.perf_counter()
        world.work()
        print(f"import of 5,000, {step}: {time.perf_counter() - start:.1f} s")
        row = admin.get(f"/student-imports/{row['id']}")
        if step == "check":
            assert row["status"] == "ready", row["problems"][:3]
            body = {"version": row["version"], "separate": []}
            admin.call("POST", f"/student-imports/{row['id']}/confirm", body)
    assert row["status"] == "saved", row["status"]
    start = time.perf_counter()
    admin.search(text="import 49")
    print(f"first search after the import: {time.perf_counter() - start:.3f} s")
    world.close()


if __name__ == "__main__":
    main()
