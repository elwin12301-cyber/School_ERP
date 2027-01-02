"""Turns transport on and runs a route through the API, on top of the fee helper."""

from typing import Any

from tests.fee_api import Fees
from tests.student_api import day, guardian

__all__ = ["Transport", "day", "turned_on"]


class Transport(Fees):
    @property
    def base(self) -> str:
        return f"/transport/schools/{self.school_id}"

    def as_person(self, person: Any) -> Transport:
        other = Transport(self.org, person)
        for name in ("year_", "item", "a", "kids", "tuition", "parts", "head_", "bus", "driver",
                     "route", "stops"):  # fmt: skip
            if hasattr(self, name):
                setattr(other, name, getattr(self, name))
        return other

    def settings(self, **change: Any) -> Any:
        found = self.get(f"{self.base}/settings")
        keys = ("enabled", "fee_head_id", "one_way_percent", "warning_days", "provider",
                "key_id", "version")  # fmt: skip
        body = {k: found[k] for k in keys} | change
        return self.call("PUT", f"{self.base}/settings", body, change.pop("status", 200))

    def vehicle(self, number: str = "TN 01 AB 1234", seats: int = 30, status: int = 201, **more):
        body = {
            "campus_id": str(self.campuses[0]), "registration": number, "seats": seats,
            "hired": False, "contractor": None, "off_road": False, "checks": ["gps"], **more,
        }  # fmt: skip
        return self.call("POST", f"{self.base}/vehicles", body, status)

    def crew(self, name: str = "Murugan", kind: str = "driver", status: int = 201, **more):
        body = {
            "campus_id": str(self.campuses[0]), "kind": kind, "staff_id": None,
            "full_name": name, "user_id": None, "licence_number": None, "status": "active",
            **more,
        }  # fmt: skip
        return self.call("POST", f"{self.base}/crew", body, status)

    def paper(self, ends: int, kind: str = "Insurance", status: int = 201, **owner: Any) -> Any:
        body = {"kind": kind, "ends_on": day(ends), **owner}
        return self.call("POST", f"{self.base}/papers", body, status)

    def add_route(self, name: str = "North", status: int = 201, **more: Any) -> Any:
        body = {
            "campus_id": str(self.campuses[0]), "name": name, "vehicle_id": None,
            "driver_id": None, "attendant_id": None, "status": "active", **more,
        }  # fmt: skip
        return self.call("POST", f"{self.base}/routes", body, status)

    def change_route(self, route: Any, status: int = 200, **change: Any) -> Any:
        keys = ("campus_id", "name", "vehicle_id", "driver_id", "attendant_id", "status",
                "version")  # fmt: skip
        body = {k: route[k] for k in keys} | change
        return self.call("PUT", f"/transport/routes/{route['id']}", body, status)

    def save_stops(self, route: Any, *names: str, status: int = 200) -> Any:
        stops = [{"name": n, "morning_at": "07:30", "afternoon_at": "16:15"} for n in names]
        body = {"stops": stops, "version": route["version"]}
        return self.call("PUT", f"/transport/routes/{route['id']}/stops", body, status)

    def amounts(self, *values: int, status: int = 200) -> Any:
        items = [{"stop_id": s["id"], "amount": a} for s, a in zip(self.stops, values, strict=True)]
        url = f"{self.base}/amounts/{self.year_['id']}"
        return self.call("PUT", url, {"items": items}, status)

    def allocate(
        self, name: str, board: int | None = 0, leave: int | None = 0, start: int = 0,
        route: Any = None, status: int = 201,
    ) -> Any:  # fmt: skip
        route = route or self.route
        body = {
            "student_id": self.id(name), "route_id": route["id"], "starts_on": day(start),
            "board_stop_id": None if board is None else route["stops"][board]["id"],
            "leave_stop_id": None if leave is None else route["stops"][leave]["id"],
        }  # fmt: skip
        return self.call("POST", f"{self.base}/allocations", body, status)

    def end(self, result: Any, on: int = 0, status: int = 200) -> Any:
        row = result["allocation"]
        body = {"ends_on": day(on), "version": row["version"]}
        return self.call("POST", f"/transport/allocations/{row['id']}/end", body, status)

    def charged(self, name: str) -> list[int]:
        """Charges of the transport head that stand, by instalment."""
        entries = self.account(name)["entries"]
        return sorted(
            e["amount"]
            for e in entries
            if e["kind"] == "charge" and e["fee_head"] == "Transport" and not e["reversed"]
        )

    def mismatches(self) -> list[Any]:
        return self.get(f"{self.base}/mismatches")["items"]

    def open(self, direction: str = "morning", on: int = 0, status: int = 200) -> Any:
        body = {"route_id": self.route["id"], "on": day(on), "direction": direction}
        return self.call("POST", "/transport/trips", body, status)

    def mark(self, trip: Any, name: str, mark: str, status: int = 200, **more: Any) -> Any:
        body = {"student_id": self.id(name), "mark": mark, **more}
        return self.call("PUT", f"/transport/trips/{trip['id']}/marks", body, status)

    def close(self, trip: Any, status: int = 200) -> Any:
        url = f"/transport/trips/{trip['id']}/close"
        return self.call("POST", url, {"version": trip["version"]}, status)


def turned_on(world: Any, *names: str, seats: int = 30, **settings: Any) -> tuple[Any, Transport]:
    """A school with transport on, one route with two stops, and students not yet on it."""
    org = world.org()
    admin = Transport(org, org.person("school_administrator", 0, name="Anita Admin"))
    admin.year_, admin.item, admin.a = admin.ready("A")
    admin.kids = {
        name: admin.add(
            name,
            section_id=admin.a["id"],
            guardians=[guardian(f"Parent of {name}", f"9{i:04d} 43210")],
        )
        for i, name in enumerate(names or ("Kavya Kumar", "Bala B"), start=1)
    }
    admin.tuition = admin.head("Tuition")
    admin.plan({admin.tuition["id"]: (100_000, 100_000)}, dues=(10, 60))
    admin.head_ = admin.head("Transport", "optional")
    admin.settings(enabled=True, fee_head_id=admin.head_["id"], **settings)
    admin.bus = admin.vehicle(seats=seats)
    admin.driver = admin.crew()
    route = admin.add_route(vehicle_id=admin.bus["id"], driver_id=admin.driver["id"])
    admin.route = admin.save_stops(route, "Anna Nagar", "Lake Road")
    admin.stops = admin.route["stops"]
    admin.amounts(50_000, 80_000)
    return org, admin
