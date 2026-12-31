"""Uses the student records API as one person, on top of the academic setup helper."""

import io
from typing import Any

import openpyxl

from tests.academic_api import Setup, day

TODAY = day()


def guardian(name: str = "Meena Kumar", phone: str = "98765 43210", **extra: Any) -> Any:
    kin = {"full_name": name, "phone": phone, **extra}
    return {"relationship": "mother", "guardian": kin}


class Records(Setup):
    def body(self, name: str = "Kavya Kumar", campus: int = 0, **extra: Any) -> dict[str, Any]:
        return {
            "full_name": name,
            "born_on": "2015-06-21",
            "gender": "female",
            "joined_on": day(-50),
            "campus_id": str(self.campuses[campus]),
            "guardians": [guardian()],
            **extra,
        }

    def add(self, name: str = "Kavya Kumar", status: int = 201, **extra: Any) -> Any:
        url = f"/schools/{self.school_id}/students"
        return self.call("POST", url, self.body(name, **extra), status)

    def student(self, student: Any, status: int = 200) -> Any:
        return self.get(
            f"/students/{student['id'] if isinstance(student, dict) else student}", status
        )

    def search(self, **body: Any) -> Any:
        return self.call("POST", "/students/search", body)["items"]

    def names(self, **body: Any) -> list[str]:
        return [x["full_name"] for x in self.search(**body)]

    def ready(self, *sections: str | None, campus: int = 0) -> tuple[Any, ...]:
        """A current year with Class 8 and its sections. Returns year, class and sections."""
        year = self.year_around_today()
        self.board()
        (item,) = self.classes("Class 8")
        return year, item, *self.sections(year, item, *sections, campus=campus)

    def enrol(self, section: Any, *students: Any, start: int = -40, **extra: Any) -> Any:
        body = {"student_ids": [s["id"] for s in students], "starts_on": day(start), **extra}
        return self.call("POST", f"/sections/{section['id']}/students", body, 201)

    def listed(self, section: Any, on: int | None = None) -> list[str]:
        query = "" if on is None else f"?on={day(on)}"
        found = self.get(f"/sections/{section['id']}/students{query}")
        return [x["full_name"] for x in found["students"]]

    def upload(
        self, path: str, data: bytes, file_name: str = "a.xlsx", status: int = 201, **form: Any
    ):
        method = "PUT" if path.endswith("photo") else "POST"
        answer = self.browser.request(method, path, files={"file": (file_name, data)}, data=form)
        assert answer.status_code == status, (answer.status_code, answer.text)
        return answer.json()


def sheet(*rows: list[Any]) -> bytes:
    book = openpyxl.Workbook()
    for row in rows:
        book.active.append(row)
    output = io.BytesIO()
    book.save(output)
    return output.getvalue()


__all__ = ["TODAY", "Records", "day", "guardian", "sheet"]
