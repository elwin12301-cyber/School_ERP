"""Turns the library on and works the desk through the API, on top of the fee helper."""

from typing import Any

from erp.core.tenancy import tenant_transaction
from erp.modules.library import lending
from tests.fee_api import Fees
from tests.student_api import day, guardian

__all__ = ["Library", "day", "morning", "turned_on"]


class Library(Fees):
    @property
    def base(self) -> str:
        return f"/library/schools/{self.school_id}"

    @property
    def desk(self) -> str:
        return f"/library/campuses/{self.campuses[0]}"

    def as_person(self, person: Any) -> Library:
        other = Library(self.org, person)
        for name in ("year_", "item", "a", "kids", "head_", "book", "who"):
            if hasattr(self, name):
                setattr(other, name, getattr(self, name))
        return other

    def settings(self, status: int = 200, **change: Any) -> Any:
        body = {**self.get(f"{self.base}/settings"), **change}
        return self.call("PUT", f"{self.base}/settings", body, status)

    def title(self, name: str = "Malgudi Days", status: int = 201) -> Any:
        body = {"name": name, "authors": "R. K. Narayan", "subject": "Fiction",
                "language": "English"}  # fmt: skip
        return self.call("POST", f"{self.base}/titles", body, status)

    def copies(self, title: Any, *numbers: str, price: int | None = 30_000) -> Any:
        body = {"campus_id": str(self.campuses[0]), "numbers": list(numbers), "price": price}
        return self.call("POST", f"/library/titles/{title['id']}/copies", body, 201)

    def lend(self, number: str, name: str, status: int = 201, **more: Any) -> Any:
        body = {"number": number, "student_id": self.id(name), **more}
        return self.call("POST", f"{self.desk}/loans", body, status)

    def give_back(self, number: str, status: int = 200) -> Any:
        return self.call("POST", f"{self.desk}/returns", {"number": number}, status)

    def reserve(self, title: Any, name: str, status: int = 201) -> Any:
        body = {"title_id": title["id"], "student_id": self.id(name)}
        return self.call("POST", f"{self.desk}/reservations", body, status)

    def act(self, charge: Any, action: str, status: int = 200, reason: str | None = None) -> Any:
        body = {"action": action, "reason": reason, "version": charge["version"]}
        return self.call("POST", f"/library/charges/{charge['id']}/actions", body, status)


def turned_on(world: Any, *names: str, **settings: Any) -> tuple[Any, Library]:
    """A school with the library on, one title with two copies, and students."""
    org = world.org()
    who = org.person("school_administrator", 0, name="Anita Admin")
    admin = Library(org, who)
    admin.who = who
    admin.year_, admin.item, admin.a = admin.ready("A")
    admin.kids = {
        name: admin.add(
            name,
            section_id=admin.a["id"],
            guardians=[guardian(f"Parent of {name}", f"9{i:04d} 43210")],
        )
        for i, name in enumerate(names or ("Kavya Kumar", "Bala B"), start=1)
    }
    admin.head_ = admin.head("Library", "optional")
    admin.settings(enabled=True, fee_head_id=admin.head_["id"], skip_holidays=False, **settings)
    admin.book = admin.title()
    admin.copies(admin.book, "L1", "L2")
    return org, admin


def morning(org: Any, admin: Library) -> None:
    """The daily job, run now. In life it is queued for nine o'clock."""
    with tenant_transaction(org.id) as db:
        lending.day_job(db, {"school_id": str(admin.school_id)})
    org.world.work()
