"""How results are worked out (research R1 to R4). No database access.

Everything is exact until a figure is shown. Grades and passing are decided from the shown figure,
so that a card never contradicts itself.

`calculate` reads the same `Rules` that a publication stores, so an old result can be worked out
again with the rules it was published with.
"""

from collections import defaultdict
from collections.abc import Collection, Mapping, Sequence
from fractions import Fraction
from typing import Any, TypedDict

FULL = 100_00  # hundredths of a percent


class PartRule(TypedDict):
    id: str
    name: str
    maximum: int
    pass_mark: int | None


class ExamRule(TypedDict):
    id: str
    name: str
    weight: int
    subjects: dict[str, list[PartRule]]


class SubjectRule(TypedDict):
    id: str
    name: str
    counted: bool


class BandRule(TypedDict):
    grade: str
    from_percent: int


class Rules(TypedDict):
    kind: str  # exam, term or year
    pass_percent: int
    decimals: int
    bands: list[BandRule]
    subjects: list[SubjectRule]
    exams: list[ExamRule]


Marks = Mapping[str, tuple[str, int | None]]  # part: state and value


def hundredths(value: float) -> int:
    """A figure sent with at most two decimals, as a whole number."""
    return round(value * 100)


def shown(value: Fraction, decimals: int) -> int:
    """Rounded half upwards, as a whole number of the smallest shown unit."""
    return int((value * 10**decimals * 2 + 1) // 2)


def figure(units: int | None, decimals: int) -> float | None:
    return None if units is None else units / 10**decimals


def reaches(units: int, decimals: int, percent: int) -> bool:
    """Whether a shown figure reaches a percentage given in hundredths."""
    needed: int = percent * 10**decimals
    return units * 100 >= needed


def grade(bands: Sequence[BandRule], units: int, decimals: int) -> str | None:
    """The highest band that begins at or below the shown figure."""
    for band in sorted(bands, key=lambda b: -b["from_percent"]):
        if reaches(units, decimals, band["from_percent"] * 100):
            return band["grade"]
    return None


def term_shares(weights: Mapping[Any, int]) -> dict[Any, float]:
    """What each exam counts within a term, from the weights of the year (research R3)."""
    total = sum(weights.values())
    return {k: round(w * 100 / total, 2) if total else 0.0 for k, w in weights.items()}


class _Subject:
    """One subject of one student while it is being added up."""

    def __init__(self) -> None:
        self.exams: list[dict[str, Any]] = []
        self.weighted: list[tuple[int, Fraction]] = []
        self.obtained = 0
        self.maximum = 0
        self.absent = False
        # By the name of a part: marks obtained, and marks needed.
        self.needed: dict[str, list[int]] = defaultdict(lambda: [0, 0])

    def add(self, exam: ExamRule, parts: Sequence[PartRule], marks: Marks, decimals: int) -> None:
        rows, obtained, maximum = [], 0, 0
        for part in parts:
            state, value = marks.get(part["id"], ("missing", None))
            rows.append(
                {
                    "part_id": part["id"],
                    "name": part["name"],
                    "maximum": part["maximum"],
                    "obtained": value if state == "mark" else None,
                    "state": state,
                }
            )
            if state in ("exempt", "missing"):
                continue
            self.absent |= state == "absent"
            obtained += value or 0
            maximum += part["maximum"]
            if part["pass_mark"] is not None:
                needed = self.needed[part["name"]]
                needed[0] += value or 0
                needed[1] += part["pass_mark"]
        share = Fraction(obtained, maximum) * 100 if maximum else None
        if share is not None:
            self.weighted.append((exam["weight"], share))
            self.obtained += obtained
            self.maximum += maximum
        self.exams.append(
            {
                "exam_name": exam["name"],
                "weight": exam["weight"],
                "parts": rows,
                "percent": None if share is None else figure(shown(share, decimals), decimals),
            }
        )

    def share(self, kind: str) -> Fraction | None:
        if not self.weighted:
            return None
        if kind == "exam":
            return self.weighted[0][1]
        total = sum(w for w, _ in self.weighted)
        return sum((w * s for w, s in self.weighted), Fraction()) / total if total else None


def calculate(
    rules: Rules, marks: Marks, takes: Collection[str], applies: Collection[str]
) -> dict[str, Any]:
    """The result of one student: the subjects they take, in the exams that apply to them."""
    kind, decimals = rules["kind"], rules["decimals"]
    subjects, counted = [], []
    used: set[str] = set()
    for subject in rules["subjects"]:
        if subject["id"] not in takes:
            continue
        found = _Subject()
        for exam in rules["exams"]:
            parts = exam["subjects"].get(subject["id"])
            if parts and exam["id"] in applies:
                found.add(exam, parts, marks, decimals)
                if found.exams[-1]["percent"] is not None:
                    used.add(exam["id"])
        if not found.exams:
            continue
        share = found.share(kind)
        units = None if share is None else shown(share, decimals)
        passed = None
        if units is not None:
            passed = reaches(units, decimals, rules["pass_percent"]) and all(
                obtained >= needed for obtained, needed in found.needed.values()
            )
            if kind == "exam" and found.absent:
                passed = False
        _share_out(found, kind)
        subjects.append(
            {
                "class_subject_id": subject["id"],
                "name": subject["name"],
                "counted": subject["counted"],
                "exams": found.exams,
                "percent": figure(units, decimals),
                "grade": None if units is None else grade(rules["bands"], units, decimals),
                "passed": passed,
            }
        )
        if subject["counted"] and share is not None:
            counted.append((found, share, passed))
    total = _total(kind, counted)
    units = None if total is None else shown(total, decimals)
    return {
        "subjects": subjects,
        "percent": figure(units, decimals),
        "grade": None if units is None else grade(rules["bands"], units, decimals),
        "passed": all(p for _, _, p in counted) if counted else None,
        "left_out": [e["name"] for e in rules["exams"] if e["id"] not in used],
    }


def _share_out(found: _Subject, kind: str) -> None:
    """Show the weights as they were used, without the exams that do not apply."""
    total = sum(w for w, _ in found.weighted)
    for exam in found.exams:
        applies = exam["percent"] is not None
        if kind == "exam":
            exam["weight"] = 100.0 if applies else 0.0
        else:
            exam["weight"] = round(exam["weight"] * 100 / total, 2) if applies and total else 0.0


def _total(kind: str, counted: Sequence[tuple[_Subject, Fraction, bool | None]]) -> Fraction | None:
    if not counted:
        return None
    if kind == "exam":
        return Fraction(
            sum(s.obtained for s, _, _ in counted) * 100, sum(s.maximum for s, _, _ in counted)
        )
    return sum((share for _, share, _ in counted), Fraction()) / len(counted)


def ranks(percents: Mapping[Any, float | None]) -> dict[Any, int | None]:
    """Equal figures share a place, and the next place is left out."""
    return {
        k: None if p is None else 1 + sum(1 for o in percents.values() if o is not None and o > p)
        for k, p in percents.items()
    }


def notices(content: Mapping[str, Any], average: Mapping[str, float]) -> list[str]:
    """What a person should look at before publishing."""
    found = []
    states = {p["state"] for s in content["subjects"] for e in s["exams"] for p in e["parts"]}
    if content["percent"] is None:
        found.append("nothing_to_calculate")
    if content["passed"] is False:
        found.append("not_passed")
    found += [s for s in ("absent", "exempt") if s in states]
    if any(
        s["percent"] is not None and abs(s["percent"] - average[s["class_subject_id"]]) >= 40
        for s in content["subjects"]
    ):
        found.append("unusual")
    return found


def overlap(first: tuple[str, str], second: tuple[str, str]) -> bool:
    """Whether two times of one day, written as 09:30, share a moment."""
    return first[0] < second[1] and second[0] < first[1]
