"""Gives guardians access to the portal through the API, and uses it as they do."""

from typing import Any

from tests.factories import NEW_PASSWORD, Browser
from tests.student_api import Records, day, guardian

NOTICE = "We keep details of your child to run the school. Ask the office for a copy."
__all__ = ["NOTICE", "Family", "Portal", "day", "guardian"]


class Portal(Records):
    """Staff who give access."""

    def notice(self, text: str = NOTICE, number: int = 0, status: int = 200) -> Any:
        url = f"/schools/{self.school_id}/portal-notice"
        return self.call("PUT", url, {"number": number, "text": text}, status)

    def listed(self, student: Any) -> list[Any]:  # type: ignore[override]
        return self.get(f"/students/{student['id']}/portal-access")

    def parent(self, student: Any, name: str | None = None) -> Any:
        found = self.listed(student)
        return next(x for x in found if name in (None, x["guardian_name"]))

    def url(self, row: Any) -> str:
        return f"/students/{row['student_id']}/guardians/{row['guardian_id']}/portal-access"

    def give(self, student: Any, name: str | None = None, status: int = 200, **extra: Any) -> Any:
        row = self.parent(student, name)
        body = {"version": row["version"], "fees": True, **extra}
        return self.call("PUT", self.url(row), body, status)

    def end(self, row: Any, status: int = 200) -> Any:
        return self.call("POST", f"{self.url(row)}/end", {"version": row["version"]}, status)

    def letters(self, *rows: Any, status: int = 201) -> Any:
        ids = list(dict.fromkeys(r["guardian_id"] for r in rows))
        body = {"guardian_ids": ids, "school_id": str(self.school_id)}
        return self.call("POST", "/portal-letters", body, status)

    def family(self, *students: Any, name: str | None = None) -> Family:
        """A guardian who got a letter, opened it and read the notice."""
        for student in students:
            row = self.give(student, name)
        (letter,) = self.letters(row)
        family = Family(self.org.browser())
        family.use(letter)
        family.read()
        return family


class Family:
    def __init__(self, browser: Browser) -> None:
        self.browser = browser

    def call(self, method: str, path: str, json: Any = None, status: int = 200) -> Any:
        answer = self.browser.request(method, path, json=json)
        assert answer.status_code == status, (path, answer.status_code, answer.text)
        return answer.json() if answer.content else None

    def get(self, path: str, status: int = 200) -> Any:
        return self.call("GET", path, status=status)

    def use(self, letter: Any, digits: str = "3210", status: int = 200, **extra: Any) -> Any:
        body = {"code": letter["code"], "phone_digits": digits, "password": NEW_PASSWORD, **extra}
        if status == 200:
            self.username = letter["username"]
        return self.call("POST", "/portal-letters/use", body, status)

    def sign_in(self) -> None:
        """Again, after time has moved."""
        body = {"identifier": self.username, "password": NEW_PASSWORD}
        self.call("POST", "/auth/sign-in", body)

    def home(self) -> Any:
        return self.get("/family")

    def read(self) -> None:
        for notice in self.home()["notices"]:
            body = {"school_id": notice["school_id"], "number": notice["number"]}
            self.call("POST", "/family/notice-readings", body, 204)

    def names(self) -> list[str]:
        return [c["full_name"] for c in self.home()["children"]]

    def child(self, student: Any, rest: str = "", status: int = 200) -> Any:
        return self.get(f"/family/children/{student['id']}{rest}", status)
