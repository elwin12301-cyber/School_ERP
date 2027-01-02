"""Story 6: who works where, what runs out soon, and the list as a spreadsheet."""

import io

import openpyxl

from tests.integration.test_hr_leaving import day, leave, ok
from tests.integration.test_hr_records import add, details, turn_on


def test_counts_expiring_documents_and_the_list(world):
    org = world.org()
    admin, base = turn_on(org)
    driver = add(admin, base, details(org))
    gone = add(admin, base, details(org, full_name="Old Hand", employment_type="contract"))
    leave(admin, gone, day(-1))
    for expires_on in (day(30), day(200)):
        made = admin.post(
            f"/hr/staff/{driver['id']}/documents",
            data={"kind": "police_check", "expires_on": expires_on},
            files={"file": ("check.pdf", b"%PDF-1.4 invented", "application/pdf")},
        )
        assert made.status_code == 200, made.text

    report = ok(admin.get(f"{base}/report"))
    assert report["by_type"] == [{"name": "permanent", "count": 1}]
    assert [c["count"] for c in report["by_campus"]] == [1]
    assert [(e["full_name"], e["expires_on"]) for e in report["expiring"]] == [
        ("Ramu Driver", day(30))
    ]

    file = admin.get(f"{base}/export")
    assert file.status_code == 200, file.text
    sheet = openpyxl.load_workbook(io.BytesIO(file.content)).active
    rows = [[c.value for c in row] for row in sheet.iter_rows()]
    assert rows[0][:2] == ["Employee number", "Name"]
    assert [r[1] for r in rows[1:]] == ["Ramu Driver"]

    teacher = org.person("teacher", 0).browser
    assert teacher.get(f"{base}/export").status_code == 403
