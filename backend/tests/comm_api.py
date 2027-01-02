"""Turns communication on and sends circulars through the API."""

from typing import Any

from sqlalchemy import text

from erp.core.tenancy import tenant_transaction

from tests.attendance_api import Attendance
from tests.portal_api import Family, Portal, guardian
from tests.student_api import day

__all__ = ["Comm", "Family", "day", "guardian", "turned_on"]

EMAIL = "meena@example.com"


class Comm(Attendance, Portal):
    url = Portal.url  # the portal's address of access, which `family` uses

    @property
    def base(self) -> str:
        return f"/comm/schools/{self.school_id}"

    def turn_on(self, **more: Any) -> Any:
        found = self.get(f"{self.base}/settings")
        body = {"version": found["version"], "enabled": True, **more}
        return self.call("PATCH", f"{self.base}/settings", body)

    def notice_body(
        self, *ids: Any, to: str = "sections", kind: str = "circular", **more: Any
    ) -> Any:
        audience = {"to": to, "ids": [i["id"] if isinstance(i, dict) else str(i) for i in ids]}
        texts = [{"language": "en", "title": "Sports day", "body": "Come at nine."}]
        return {"kind": kind, "audience": audience, "texts": texts, **more}

    def write(self, *ids: Any, status: int = 200, **more: Any) -> Any:
        return self.call("POST", f"{self.base}/circulars", self.notice_body(*ids, **more), status)

    def act(self, row: Any, action: str, status: int = 200, **more: Any) -> Any:
        url = f"/comm/circulars/{row['id']}/{action}"
        return self.call("POST", url, {"version": row["version"], **more}, status)

    def send(self, *ids: Any, **more: Any) -> Any:
        """Written, sent and delivered."""
        row = self.act(self.write(*ids, **more), "send")
        self.org.world.work()
        return row

    def reached(self, row: Any, query: str = "") -> list[Any]:
        return self.get(f"/comm/circulars/{row['id']}/reached{query}")["items"]


def turned_on(world: Any, *names: str, sections: tuple[str, ...] = ("A",), **guardian_extra: Any):
    """A school with the feature on, and one student in the first section for each name."""
    org = world.org()
    admin = Comm(org, org.person("school_administrator", 0, name="Anita Admin"))
    admin.year_, admin.item, *found = admin.ready(*sections)
    admin.a, admin.sections_ = found[0], found
    admin.kids = {
        name: admin.add(
            name,
            section_id=admin.a["id"],
            guardians=[
                guardian(
                    f"Parent of {name}",
                    f"9{i:04d} 43210",
                    **{"email": f"{name.split()[0].lower()}.parent@example.com", **guardian_extra},
                )
            ],
        )
        for i, name in enumerate(names or ("Kavya Kumar",), start=1)
    }
    admin.notice()
    admin.turn_on()
    return org, admin


def due(org: Any, kind: str = "comm_send") -> None:
    """Brings waiting jobs forward. The queue goes by the database's clock, not the program's."""
    with tenant_transaction(org.id) as db:
        db.execute(
            text("UPDATE jobs SET run_after = now() WHERE kind = :kind AND status = 'queued'"),
            {"kind": kind},
        )
    org.world.work()
