"""Story 9: figures, the download, and the deletion of old details."""

import io
from datetime import timedelta

import openpyxl
from sqlalchemy import select

from erp.adapters import storage
from erp.core import clock
from erp.core.tenancy import tenant_transaction
from erp.modules.admissions import cleanup
from erp.modules.admissions.models import ApplicantDocument, Application, Enquiry
from erp.modules.audit.models import AuditEvent
from tests.integration.test_admission_applying import form, opened
from tests.integration.test_admission_enquiries import enquiry


def a_round(staff, base):
    [row] = staff.get(f"{base}/rounds").json()
    return row["id"]


def apply(staff, base, class_id, name, **more):
    body = {**form(class_id, name=name), "source": "office", **more}
    body.pop("is_parent", None)
    made = staff.post(f"{base}/applications", json=body)
    assert made.status_code == 201, made.text
    return made.json()


def test_the_figures_match_the_lists_and_show_where_families_came_from(world):
    _, _, staff, base, class_id = opened(world, documents=[])
    called = staff.post(f"{base}/enquiries", json=enquiry()).json()
    staff.post(f"{base}/enquiries", json=enquiry(contact_name="Om Pal", source="visit"))
    apply(staff, base, class_id, "Mina Das", enquiry_id=called["id"])
    apply(staff, base, class_id, "Ravi Pal")
    report = staff.get(f"/admission-rounds/{a_round(staff, base)}/report")
    assert report.status_code == 200, report.text
    [row] = [c for c in report.json()["classes"] if c["round_class_id"] == str(class_id)]
    listed = staff.get(f"{base}/applications?round_class_id={class_id}").json()["items"]
    assert row["applications"] == len(listed) == 2
    sources = {s["source"]: s for s in report.json()["sources"]}
    assert sources["phone"] == {"source": "phone", "enquiries": 1, "applications": 1, "admitted": 0}
    assert (sources["visit"]["enquiries"], sources["visit"]["applications"]) == (1, 0)


def test_the_download_holds_the_round_and_is_recorded(world):
    org, _, staff, base, class_id = opened(world, documents=[])
    apply(staff, base, class_id, "=Mina Das")
    got = staff.get(f"/admission-rounds/{a_round(staff, base)}/export")
    assert got.status_code == 200, got.text
    sheet = openpyxl.load_workbook(io.BytesIO(got.content)).worksheets[0]
    rows = list(sheet.iter_rows(values_only=True))
    assert rows[1][1] == "=Mina Das" and sheet["B2"].data_type == "s"
    with tenant_transaction(org.id) as db:
        query = select(AuditEvent).where(AuditEvent.action == "admission_list.downloaded")
        assert db.scalars(query).one().new_values["rows"] == 1


def test_details_of_those_not_admitted_are_deleted_after_the_period(world, monkeypatch):
    org, _, staff, base, class_id = opened(world, documents=[])
    gone = apply(staff, base, class_id, "Mina Das")
    stays = apply(staff, base, class_id, "Ravi Pal")
    address = f"/admission-applications/{gone['id']}"
    pdf = ("file.pdf", b"%PDF-1.4 invented", "application/pdf")
    added = staff.post(f"{address}/documents", data={"kind": "photograph"}, files={"file": pdf})
    assert added.status_code == 201, added.text
    version = staff.get(address).json()["version"]
    left = staff.patch(address, json={"version": version, "withdraw": True, "reason": "Moved"})
    assert left.status_code == 200, left.text
    closed = staff.post(f"{base}/enquiries", json=enquiry()).json()
    body = {"version": 1, "status": "closed", "reason": "Moved away"}
    staff.patch(f"/enquiries/{closed['id']}", json=body)
    with tenant_transaction(org.id) as db:
        key = db.scalars(select(ApplicantDocument.file_key)).one()

    def run(later):
        now = clock.now() + later
        monkeypatch.setattr(clock, "now", lambda: now)
        with tenant_transaction(org.id) as db:
            cleanup.run(db, {})
        monkeypatch.undo()

    run(timedelta(days=300))  # the usual period is 12 months
    assert storage.read(org.id, key)
    run(timedelta(days=400))
    with tenant_transaction(org.id) as db:
        rows = {r.number: r for r in db.scalars(select(Application))}
        assert rows[gone["number"]].full_name is None and rows[gone["number"]].born_on is None
        assert rows[stays["number"]].full_name == "Ravi Pal"
        assert db.scalars(select(ApplicantDocument)).all() == []
        assert db.scalars(select(Enquiry.contact_name)).one() is None
    assert not (storage.get_settings().upload_dir / key).exists()
    assert staff.get(address).status_code == 404
    listed = staff.get(f"{base}/applications?round_class_id={class_id}").json()["items"]
    assert sorted(r["full_name"] for r in listed) == ["", "Ravi Pal"]
    assert listed[0]["number"] and len(listed) == 2
