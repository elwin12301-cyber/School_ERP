"""Uses the attendance API as one person, on top of the student records helper."""

from datetime import date
from typing import Any

from tests.student_api import Records, day


class Attendance(Records):
    def as_person(self, person: Any) -> Attendance:
        other = Attendance(self.org, person)
        other.a = self.a
        return other

    def school(self, *names: str, sections: tuple[str, ...] = ("A",)) -> Attendance:
        """A current year with Class 8 and its students in the first section."""
        self.year_, self.item, *found = self.ready(*sections)
        self.a, self.sections_ = found[0], found
        self.kids = {n: self.add(n, section_id=self.a["id"]) for n in names}
        return self

    def class_teacher(self, start: int = -60, section: Any = None) -> Attendance:
        person = self.org.person("teacher", 0)
        self.work_ = self.assign(section or self.a, person, day(start))
        return self.as_person(person)

    def url(self, on: int = 0, section: Any = None) -> str:
        return f"/sections/{(section or self.a)['id']}/attendance/{day(on)}"

    def register(self, on: int = 0, status: int = 200, section: Any = None) -> Any:
        return self.get(self.url(on, section), status)

    def marks(self, on: int = 0, section: Any = None, reason: Any = None, **given: str) -> Any:
        """Everyone present, except those named by the first word of their name."""
        found = self.register(on, section=section)
        return {
            "version": found["version"],
            "reason": reason,
            "marks": [
                {
                    "student_id": s["student_id"],
                    "status": given.get(s["full_name"].split()[0], s["status"] or s["proposed"]),
                }
                for s in found["students"]
            ],
        }

    def mark(
        self, on: int = 0, status: int = 200, section: Any = None, reason: Any = None, **marks: str
    ) -> Any:
        body = self.marks(on, section, reason, **marks)
        return self.call("PUT", self.url(on, section), body, status)

    def statuses(self, on: int = 0) -> dict[str, str | None]:
        return {s["full_name"].split()[0]: s["status"] for s in self.register(on)["students"]}

    def limit(self, days: int, low: int | None = None) -> None:
        url = f"/schools/{self.school_id}/attendance-settings"
        now = self.get(url)["version"]
        body = {"version": now, "edit_days": days, "low_percentage": low}
        self.call("PATCH", url, body)

    def days_url(self, name: str = "school-days") -> str:
        return f"/academic-years/{self.year_['id']}/{name}"

    def month(self, on: int = 0) -> Any:
        month = date.fromisoformat(day(on)).strftime("%Y-%m")
        return self.get(f"/sections/{self.a['id']}/attendance-month?month={month}")

    def total(self, name: str) -> tuple[float, int, float | None]:
        kid = self.kids[name]["id"]
        found = self.get(f"/students/{kid}/attendance?year_id={self.year_['id']}")
        return found["attended"], found["held"], found["percentage"]
