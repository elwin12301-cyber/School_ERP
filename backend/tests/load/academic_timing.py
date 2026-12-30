"""SC-004 and R11: how long the server works for each setup screen of a large school.

Builds a school with 100 sections and 200 teachers in the test database, then asks for everything
that each screen needs, one request after another. The network and the browser are not included.
Run: docker compose exec api python -m tests.load.academic_timing
"""

import sys
import time
from collections.abc import Callable
from datetime import date
from itertools import cycle
from uuid import UUID, uuid7

from sqlalchemy import select

from erp.core.tenancy import tenant_transaction
from erp.modules.academics.models import TeacherAssignment, YearClass
from tests.academic_api import Setup, day
from tests.conftest import create_app  # sets the test environment
from tests.factories import Mailbox, World

LIMIT = 2.0
ROUNDS = 40
SECTIONS, TEACHERS, CLASSES, SUBJECTS = 100, 200, 20, 12


def build(world: World) -> tuple[Setup, dict[str, str]]:
    org = world.org(schools=1, campuses=2)
    owner = Setup(org, org.person("school_administrator", 0))
    teachers = [
        cycle([org.person("teacher", 0, campus) for _ in range(TEACHERS // 2)])
        for campus in range(2)
    ]
    year = owner.year("This year", day(-100), day(200))
    year = owner.make_current(year)
    owner.board()
    subjects = owner.subjects(*(f"Subject {i}" for i in range(SUBJECTS)))
    rows = []
    for item in owner.classes(*(f"Class {i}" for i in range(CLASSES))):
        taught = owner.teach(year, item, *subjects)["subjects"]
        for campus in range(2):
            names = [f"S{n}" for n in range(SECTIONS // CLASSES)][campus::2]
            for section in owner.sections(year, item, *names, campus=campus):
                rows.append((section, campus, [None, *(s["id"] for s in taught)]))
    with tenant_transaction(org.id) as db:
        query = select(YearClass.class_id, YearClass.id)
        known = {str(class_id): id_ for class_id, id_ in db.execute(query).tuples()}
        for section, campus, work in rows:
            for subject in work:
                db.add(
                    TeacherAssignment(
                        id=uuid7(),
                        organization_id=org.id,
                        year_class_id=known[section["class_id"]],
                        section_id=UUID(section["id"]),
                        user_id=next(teachers[campus]).id,
                        class_subject_id=UUID(subject) if subject else None,
                        starts_on=date.fromisoformat(day(-50)),
                    )
                )
    places = {"year": year["id"], "class": rows[0][0]["class_id"], "section": rows[0][0]["id"]}
    return owner, {**places, "school": str(owner.school_id), "campus": str(owner.campuses[0])}


def measure(work: Callable[[], object], rounds: int = ROUNDS) -> tuple[float, float]:
    taken = []
    for _ in range(rounds):
        started = time.perf_counter()
        work()
        taken.append(time.perf_counter() - started)
    taken.sort()
    return taken[len(taken) // 2], taken[max(0, -(-len(taken) * 95 // 100) - 1)]


def main() -> int:
    world = World(create_app(), Mailbox())
    owner, at = build(world)
    year, school = f"/academic-years/{at['year']}", f"/schools/{at['school']}"
    screens = {
        "Academic setup": [f"{school}/academic-years", f"{year}/progress", f"{year}/classes"],
        "Academic year": [year],
        "Boards and classes": [f"{school}/boards", f"{school}/classes", "/academic-suggestions"],
        "Subjects": [f"{school}/subjects"],
        "Class": [
            year,
            f"{year}/classes",
            f"{year}/sections?class_id={at['class']}",
        ],
        "Section": [
            f"/sections/{at['section']}",
            f"/sections/{at['section']}/teachers",
            f"{year}/classes",
        ],
        "Choose a teacher": [f"/campuses/{at['campus']}/assignable-staff?q=Asha"],
    }
    results = {}
    for name, paths in screens.items():
        # Every screen also asks who is signed in, and for the schools.
        everything = ["/me", "/schools", *paths]
        results[name] = measure(lambda e=everything: [owner.get(p) for p in e])

    counts = {}

    def copy(preview: bool, first: int = 300) -> None:
        body = {
            "name": f"Copy {first}",
            "starts_on": day(first),
            "ends_on": day(first + 200),
            "include": ["class_subjects", "sections", "teachers"],
            "preview": preview,
        }
        counts.update(owner.call("POST", f"{year}/copy", body))

    later = iter(range(300, 9000, 201))
    results["Copy, preview"] = measure(lambda: copy(True), 10)
    results["Copy, saved"] = measure(lambda: copy(False, next(later)), 10)
    world.close()
    print({k: v for k, v in counts.items() if isinstance(v, int)}, "left out:", counts["left_out"])
    print(f"{'':22}{'middle':>8}{'95%':>8}  seconds")
    for name, (middle, slow) in results.items():
        print(f"{name:22}{middle:8.3f}{slow:8.3f}{'  TOO SLOW' if slow > LIMIT else ''}")
    return int(any(slow > LIMIT for _, slow in results.values()))


if __name__ == "__main__":
    sys.exit(main())
