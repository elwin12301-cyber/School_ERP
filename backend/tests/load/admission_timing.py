"""Times admissions with 2,000 applications in a round while 200 families send theirs (SC-010, R11).

The families come as fast as they are answered, which is faster than the ten minutes of SC-010. Each
sends the form with one document and then opens the application. Meanwhile staff look at the lists.

Run: docker compose exec api python -m tests.load.admission_timing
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
from erp.core import request_context
from erp.core.settings import get_settings
from erp.core.tenancy import tenant_transaction
from erp.main import create_app
from tests.factories import Mailbox, World
from tests.integration.test_admission_applying import PDF, form, opened, send

APPLICATIONS, FAMILIES, AT_ONCE, LOOKS = 2_000, 200, 8, 25

# Copies of one real application, each with its guardian and its document.
COPIES = """
INSERT INTO applications (id, organization_id, school_id, campus_id, round_class_id, number,
  full_name, search_name, born_on, gender, notice_id, consented_at, source, status)
SELECT gen_random_uuid(), organization_id, school_id, campus_id, round_class_id, 'OLD-' || n,
  'Child ' || n, 'child ' || n, born_on - (n % 300), gender,
  notice_id, consented_at, source, 'received'
FROM applications, generate_series(1, :count) n
"""
GUARDIANS = """
INSERT INTO applicant_guardians (id, organization_id, application_id, position, full_name,
  relationship, phone, is_main)
SELECT gen_random_uuid(), organization_id, id, 0, 'Parent', 'mother', '+919000012345', true
FROM applications WHERE number LIKE 'OLD-%'
"""


def main() -> None:
    cli.migrate()
    world = World(create_app(), Mailbox())
    world.work()
    org, setup, staff, base, class_id = opened(world)
    assert send(org.browser(), setup, form(class_id)).status_code == 201
    with tenant_transaction(org.id) as db:
        db.execute(text(COPIES), {"count": APPLICATIONS - 1})
        db.execute(text(GUARDIANS))
    with create_engine(get_settings().database_url("owner")).begin() as owner:
        owner.execute(text("ANALYZE"))
    [round_] = staff.get(f"{base}/rounds").json()
    first = staff.get(f"{base}/applications").json()["items"][0]
    print(APPLICATIONS, "applications ready")

    # Each family comes from its own address, as real ones do. Limits are counted by address.
    usual = request_context.client_ip
    request_context.client_ip = lambda r: r.headers.get("x-load-address") or usual(r)
    times, lock = defaultdict(list), threading.Lock()

    def timed(name, ask, path, wanted=200, **more):
        begin = time.perf_counter()
        answer = ask(path, **more)
        took = time.perf_counter() - begin
        assert answer.status_code == wanted, (path, answer.status_code, answer.text[:300])
        with lock:
            times[name].append(took)
        return answer

    def family(n):
        browser = org.browser()
        browser.headers["x-load-address"] = f"10.0.{n // 250}.{n % 250 + 1}"
        timed("admission page", browser.get, "/apply/schools")
        sent = timed(
            "send the form",
            browser.post,
            f"/apply/schools/{setup.school_id}/applications",
            201,
            json=form(class_id, name=f"New Child {n}"),
            headers={"Idempotency-Key": f"family-{n}"},
        ).json()
        again = {"number": sent["number"], "code": sent["code"]}
        timed("open with the code", browser.post, "/apply/open", json=again)
        timed(
            "add a document",
            browser.post,
            "/apply/application/documents",
            201,
            data={"kind": "birth_certificate"},
            files={"file": ("birth.pdf", PDF, "application/pdf")},
        )
        timed("my application", browser.get, "/apply/application")

    screens = {
        "list": f"{base}/applications",
        "search": f"{base}/applications?q=child+19",
        "missing documents": f"{base}/applications?missing=true",
        "application": f"/admission-applications/{first['id']}",
        "figures": f"/admission-rounds/{round_['id']}/report",
        "places": f"/admission-rounds/{round_['id']}/seats",
    }

    def office():
        for _ in range(LOOKS):
            for name, path in screens.items():
                timed(name, staff.get, path)

    begin = time.perf_counter()
    with ThreadPoolExecutor(AT_ONCE + 1) as pool:
        looking = pool.submit(office)
        list(pool.map(family, range(FAMILIES)))
        looking.result()
    took = time.perf_counter() - begin
    timed("download all", staff.get, f"/admission-rounds/{round_['id']}/export")

    everything = [t for some in times.values() for t in some]
    print(f"{len(everything)} requests in {took:.0f} s, {len(everything) / took:.0f} each second")
    for name, some in [*times.items(), ("everything", everything)]:
        slow = statistics.quantiles(some, n=20)[-1] if len(some) > 1 else some[0]
        print(f"{name:20} median {statistics.median(some):.3f} s, 95% within {slow:.3f} s")
    world.close()


if __name__ == "__main__":
    main()
