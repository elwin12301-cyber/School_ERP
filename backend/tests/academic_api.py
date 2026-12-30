"""Uses the academic setup API as one person, and checks the status of every answer."""

from datetime import timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from erp.core import clock
from tests.factories import Browser, Org, Person

TERMS = [
    {"name": "Term 1", "starts_on": "2026-06-01", "ends_on": "2026-09-30"},
    {"name": "Term 2", "starts_on": "2026-10-05", "ends_on": "2027-03-31"},
]


def day(offset: int = 0) -> str:
    """A date near today, in the time zone of the test customers."""
    return str(clock.now().astimezone(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=offset))


class Setup:
    def __init__(self, org: Org, person: Person, school: int = 0) -> None:
        self.org = org
        self.person = person
        self.browser: Browser = person.browser
        self.school_id = org.schools[school].id
        self.campuses = org.schools[school].campuses

    def call(self, method: str, path: str, json: Any = None, status: int = 200) -> Any:
        answer = self.browser.request(method, path, json=json)
        assert answer.status_code == status, (method, path, answer.status_code, answer.text)
        return answer.json() if answer.content else None

    def get(self, path: str, status: int = 200) -> Any:
        return self.call("GET", path, status=status)

    def refused(self, method: str, path: str, json: Any, status: int, code: str) -> dict[str, str]:
        answer = self.call(method, path, json, status)
        assert answer["code"] == code, answer
        return answer["fields"]

    def year(
        self,
        name: str = "2026-27",
        starts_on: str = "2026-06-01",
        ends_on: str = "2027-03-31",
        terms: Any = (),
        status: int = 201,
    ) -> Any:
        body = {"name": name, "starts_on": starts_on, "ends_on": ends_on, "terms": list(terms)}
        return self.call("POST", f"/schools/{self.school_id}/academic-years", body, status)

    def year_around_today(self, name: str = "This year") -> Any:
        """A current year that started 100 days ago."""
        return self.make_current(self.year(name, day(-100), day(200)))

    def years(self) -> Any:
        return self.get(f"/schools/{self.school_id}/academic-years")

    def make_current(self, year: Any, closes: str | None = None, status: int = 200) -> Any:
        body = {"version": year["version"], "closes_year_id": closes}
        return self.call("POST", f"/academic-years/{year['id']}/make-current", body, status)

    def board(self, name: str = "CBSE", status: int = 201) -> Any:
        return self.call("POST", f"/schools/{self.school_id}/boards", {"name": name}, status)

    def classes(self, *names: str, board: Any = None, status: int = 201) -> Any:
        body: dict[str, Any] = {"names": list(names)}
        if board:
            body["board_id"] = board["id"]
        return self.call("POST", f"/schools/{self.school_id}/classes", body, status)

    def listed_classes(self) -> Any:
        return self.get(f"/schools/{self.school_id}/classes")

    def subjects(self, *names: str, status: int = 201) -> Any:
        body = {"subjects": [{"name": n} for n in names]}
        return self.call("POST", f"/schools/{self.school_id}/subjects", body, status)

    def year_class(self, year: Any, item: Any) -> Any:
        return self.get(f"/academic-years/{year['id']}/classes/{item['id']}")

    def teach(self, year: Any, item: Any, *subjects: Any, optional: Any = (), **extra: Any) -> Any:
        """Set the subjects of a class. Returns the class in this year."""
        body = {
            "version": self.year_class(year, item)["version"],
            "subjects": [
                {
                    "subject_id": s["id"],
                    "requirement": "optional" if s in optional else "compulsory",
                }
                for s in (*subjects, *optional)
            ],
            **extra,
        }
        self.call("PUT", f"/academic-years/{year['id']}/classes/{item['id']}/subjects", body)
        return self.year_class(year, item)

    def sections(
        self, year: Any, item: Any, *names: str | None, campus: int = 0, status: int = 201
    ) -> Any:
        body = {
            "class_id": item["id"],
            "campus_id": str(self.campuses[campus]),
            "sections": [{"name": n} for n in names],
        }
        return self.call("POST", f"/academic-years/{year['id']}/sections", body, status)

    def assign(
        self,
        section: Any,
        person: Person | UUID,
        starts_on: str,
        subject: Any = None,
        status: int = 201,
    ) -> Any:
        body = {
            "user_id": str(person.id if isinstance(person, Person) else person),
            "starts_on": starts_on,
            "class_subject_id": subject["id"] if subject else None,
        }
        return self.call("POST", f"/sections/{section['id']}/teachers", body, status)
