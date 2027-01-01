"""Uses the exam API as one person, on top of the student records helper."""

import secrets
from typing import Any

from tests.student_api import Records, day

TERMS = [
    {"name": "First term", "starts_on": day(-100), "ends_on": day(-10)},
    {"name": "Second term", "starts_on": day(-9), "ends_on": day(200)},
]
BANDS = [("A1", 91), ("A2", 81), ("B1", 71), ("B2", 61), ("C", 33), ("E", 0)]
Given = int | float | str | None


def units(mark: Given) -> dict[str, Any]:
    """A mark as sent to the API: a number, "absent", "exempt" or None to take it away."""
    if isinstance(mark, int | float):
        return {"state": "mark", "value": round(mark * 100)}
    return {"state": mark or "empty", "value": None}


class Exams(Records):
    """Class 8 with sections A and B, Maths (theory and practical), Science and optional Art.

    Half-yearly counts 40% and is over. Annual counts 60% and belongs to the second term.
    """

    KEPT = (
        "year_", "item", "a", "b", "subject", "scale", "area_scale", "area", "half", "annual",
        "kids", "plan_", "terms",
    )  # fmt: skip

    def as_person(self, person: Any) -> Exams:
        other = Exams(self.org, person)
        for name in self.KEPT:
            setattr(other, name, getattr(self, name))
        return other

    def teacher(self, *subjects: str, section: Any = None, start: int = -60) -> Exams:
        """A teacher of some subjects, or the class teacher if none is named."""
        person = self.org.person("teacher", 0)
        for name in subjects or (None,):
            subject = {"id": self.subject[name]} if name else None
            self.assign(section or self.a, person, day(start), subject)
        return self.as_person(person)

    def ready_for_exams(self, *names: str, plan: bool = True) -> Exams:
        self.year_ = self.make_current(self.year("This year", day(-100), day(200), TERMS))
        self.board()
        (self.item,) = self.classes("Class 8")
        maths, science, art = self.subjects("Maths", "Science", "Art")
        found = self.teach(self.year_, self.item, maths, science, optional=(art,))
        self.subject = {s["name"]: s["id"] for s in found["subjects"]}
        self.a, self.b = self.sections(self.year_, self.item, "A", "B")
        self.kids = {n: self.add(n, section_id=self.a["id"]) for n in names}
        self.scale = self.grading("Main", BANDS)
        self.area_scale = self.grading("Areas", [("Good", 0), ("Fair", 0)], "co_scholastic")
        url = f"/schools/{self.school_id}/co-scholastic-areas"
        self.area = self.call("POST", url, {"name": "Discipline"}, 201)
        terms = {t["name"]: t["id"] for t in self.year_["terms"]}
        self.half = self.exam("Half-yearly", -30, -20, terms["First term"])
        self.annual = self.exam("Annual", -5, 5, terms["Second term"])
        self.terms = terms
        self.plan_ = self.save_plan() if plan else None
        return self

    def grading(self, name: str, bands: Any, kind: str = "scholastic", status: int = 201) -> Any:
        rows = [{"grade": g, "from_percent": p, "description": None} for g, p in bands]
        body = {"name": name, "kind": kind, "bands": rows}
        return self.call("POST", f"/schools/{self.school_id}/grading-scales", body, status)

    def exam(self, name: str, start: int, end: int, term: Any = None, status: int = 201) -> Any:
        body = {"name": name, "starts_on": day(start), "ends_on": day(end), "term_id": term}
        return self.call("POST", f"/academic-years/{self.year_['id']}/exams", body, status)

    @property
    def plan_url(self) -> str:
        return f"/academic-years/{self.year_['id']}/assessment-plans/{self.item['id']}"

    def parts(self, name: str) -> list[dict[str, Any]]:
        if name == "Maths":
            return [
                {"name": "Theory", "maximum": 8000, "pass_mark": 2600},
                {"name": "Practical", "maximum": 2000, "pass_mark": None},
            ]
        return [{"name": "Theory", "maximum": 10000, "pass_mark": None}]

    def plan_body(self, weights: tuple[float, ...] = (40, 60)) -> dict[str, Any]:
        return {
            "version": 0,
            "scale_id": self.scale["id"],
            "area_scale_id": self.area_scale["id"],
            "area_ids": [self.area["id"]],
            "pass_percent": 33,
            "decimals": 0,
            "subjects": [
                {"class_subject_id": i, "counted": n != "Art"} for n, i in self.subject.items()
            ],
            "exams": [
                {
                    "exam_id": e["id"],
                    "weight": w,
                    "subjects": [
                        {"class_subject_id": i, "parts": self.parts(n)}
                        for n, i in self.subject.items()
                    ],
                }
                for e, w in zip((self.half, self.annual), weights, strict=True)
            ],
        }

    def save_plan(self, status: int = 200, **changes: Any) -> Any:
        return self.call("PUT", self.plan_url, {**self.plan_body(), **changes}, status)

    def current_plan(self) -> dict[str, Any]:
        """The plan as the screen sends it back."""
        found = self.get(self.plan_url)
        return {k: found[k] for k in self.plan_body()}

    # Marks

    def id(self, name: str) -> str:
        return self.kids[name]["id"]

    def url(self, subject: str = "Maths", exam: Any = None, section: Any = None) -> str:
        return (
            f"/exams/{(exam or self.half)['id']}/sections/{(section or self.a)['id']}"
            f"/subjects/{self.subject[subject]}/marks"
        )

    def sheet(self, subject: str = "Maths", exam: Any = None, section: Any = None) -> Any:
        return self.get(self.url(subject, exam, section))

    def enter(
        self, subject: str, marks: dict[str, Any], exam: Any = None, section: Any = None,
        versions: dict[str, int] | None = None, status: int = 200,
    ) -> Any:  # fmt: skip
        """Marks by name. Give one mark, or one for each part."""
        sheet = self.sheet(subject, exam, section)
        known = {s["student_id"]: s["version"] for s in sheet["students"]}
        rows = []
        for name, given in marks.items():
            each = given if isinstance(given, tuple) else (given,)
            pairs = zip(sheet["parts"], each, strict=False)
            rows.append(
                {
                    "student_id": self.id(name),
                    "version": (versions or {}).get(name, known.get(self.id(name), 0)),
                    "marks": [{"part_id": p["id"], **units(m)} for p, m in pairs],
                }
            )
        return self.call("PUT", self.url(subject, exam, section), {"students": rows}, status)

    def submit(self, subject: str, exam: Any = None, section: Any = None, status: int = 200) -> Any:
        url = self.url(subject, exam, section)
        version = max(self.get(url)["version"], 1)
        return self.call("POST", f"{url}/submit", {"version": version}, status)

    def fill(self, exam: Any = None, **marks: dict[str, Any]) -> None:
        """Enter and submit whole sheets, given by subject."""
        for subject, given in marks.items():
            assert not self.enter(subject, given, exam)["problems"]
            self.submit(subject, exam)

    def fill_half(self) -> None:
        """Anu: 75 and 82. Bala: 38 without the pass mark of the theory, and absent. Chitra: 50."""
        self.fill(
            Maths={"Anu A": (60, 15), "Bala B": (20, 18), "Chitra C": ("exempt", "exempt")},
            Science={"Anu A": 82, "Bala B": "absent", "Chitra C": 50},
        )

    def fill_annual(self) -> None:
        self.fill(
            self.annual,
            Maths={"Anu A": (72, 20), "Bala B": (40, 12), "Chitra C": (30, 10)},
            Science={"Anu A": 70, "Bala B": 48, "Chitra C": 61},
        )

    # Results

    def period(self, period: Any = None, kind: str = "exam") -> str:
        return f"?kind={kind}&period_id={(period or self.half)['id']}"

    def preview(self, period: Any = None, kind: str = "exam", section: Any = None) -> Any:
        where = f"/sections/{(section or self.a)['id']}/result-preview"
        return self.get(where + self.period(period, kind))

    def publish(
        self, period: Any = None, kind: str = "exam", section: Any = None, status: int = 201,
        digest: str | None = None, key: str | None = None,
    ) -> Any:  # fmt: skip
        digest = digest or self.preview(period, kind, section)["digest"]
        body = {"kind": kind, "period_id": (period or self.half)["id"], "digest": digest}
        url = f"/sections/{(section or self.a)['id']}/publications"
        return self.keyed(url, body, status, key)

    def keyed(self, path: str, body: Any, status: int = 201, key: str | None = None) -> Any:
        headers = {"Idempotency-Key": key or secrets.token_hex(12)}
        answer = self.browser.post(path, json=body, headers=headers)
        assert answer.status_code == status, (path, answer.status_code, answer.text)
        return answer.json()

    def cards(self, period: Any = None, kind: str = "exam", section: Any = None) -> dict[str, Any]:
        where = f"/sections/{(section or self.a)['id']}/report-cards"
        return {c["content"]["full_name"]: c for c in self.get(where + self.period(period, kind))}

    def correct(self, card: Any, status: int = 201, **body: Any) -> Any:
        url = f"/report-cards/{card['id']}/corrections"
        return self.keyed(url, {"reason": "Counted wrongly", **body}, status)

    def decide(
        self, request: Any, approve: bool = True, status: int = 200, note: Any = None
    ) -> Any:
        body = {"version": request["version"], "approve": approve, "note": note}
        return self.call("POST", f"/result-corrections/{request['id']}/decision", body, status)


__all__ = ["BANDS", "Exams", "day", "units"]
