"""Reads the rows of an import file and finds what is wrong with them (FR-022, FR-023)."""

import hashlib
from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select, tuple_

from erp.adapters import spreadsheet
from erp.core.errors import AppError
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.academics.public import SectionInfo, YearInfo
from erp.modules.students import rules, settings, visibility
from erp.modules.students.models import (
    AdmissionNumber,
    Enrolment,
    Guardian,
    GuardianLink,
    Student,
)

MAX_ROWS = 5_000
REQUIRED = {"full_name", "born_on", "gender", "joined_on", "guardian1_name", "guardian1_relation"}
COLUMNS = {
    "full_name": "Student name",
    "born_on": "Date of birth",
    "gender": "Gender",
    "number": "Admission number",
    "joined_on": "Joining date",
    "class": "Class",
    "section": "Section",
    "roll_number": "Roll number",
    "combination": "Combination",
    "optional_subjects": "Optional subjects",
    "address": "Address",
    "mother_tongue": "Mother tongue",
    "nationality": "Nationality",
    "previous_school": "Previous school",
    "guardian1_name": "Guardian 1 name",
    "guardian1_relation": "Guardian 1 relationship",
    "guardian1_phone": "Guardian 1 phone",
    "guardian1_email": "Guardian 1 email",
    "guardian2_name": "Guardian 2 name",
    "guardian2_relation": "Guardian 2 relationship",
    "guardian2_phone": "Guardian 2 phone",
    "guardian2_email": "Guardian 2 email",
}
REPORTING = {"pen": "PEN", "apaar_id": "APAAR ID", "social_category": "Social category"}
LIMITS = {
    "full_name": 200,
    "number": 30,
    "address": 500,
    "mother_tongue": 50,
    "nationality": 50,
    "previous_school": 200,
    "guardian1_name": 200,
    "guardian2_name": 200,
    "guardian1_email": 254,
    "guardian2_email": 254,
    "pen": 20,
    "apaar_id": 20,
    "social_category": 50,
}
GENDERS = {
    **dict.fromkeys(("female", "f", "girl"), "female"),
    **dict.fromkeys(("male", "m", "boy"), "male"),
    "other": "other",
    **dict.fromkeys(("not stated", "not_stated"), "not_stated"),
}
RELATIONS = {
    **{r: r for r in ("mother", "father", "grandparent", "sibling", "relative", "other")},
    "legal guardian": "legal_guardian",
    "guardian": "legal_guardian",
}


@dataclass
class Person:
    """A guardian as written in one row."""

    name: str
    relation: str
    phone: str | None
    email: str | None

    @property
    def key(self) -> str | None:
        """The same name and phone number probably mean the same person."""
        if self.phone is None:
            return None
        text = f"{rules.search_form(self.name)}|{self.phone}"
        return hashlib.sha256(text.encode()).hexdigest()[:16]


@dataclass
class Row:
    number: int  # in the file
    values: dict[str, Any]
    guardians: list[Person]
    section: SectionInfo | None = None
    combination_id: UUID | None = None
    subject_ids: list[UUID] = field(default_factory=list)


@dataclass
class Checked:
    rows: list[Row] = field(default_factory=list)
    problems: list[dict[str, Any]] = field(default_factory=list)
    left_out: list[int] = field(default_factory=list)
    shared: dict[str, dict[str, Any]] = field(default_factory=dict)
    existing: dict[str, UUID] = field(default_factory=dict)  # guardian by key

    def problem(self, row: int, column: str | None, code: str) -> None:
        heading = {**COLUMNS, **REPORTING}.get(column) if column else None
        self.problems.append({"row": row, "column": heading, "code": code})


def reporting(ctx: Context, school_id: UUID, campus_id: UUID) -> list[str]:
    """Restricted columns: only those turned on, for people who may see them."""
    from erp.modules.access import public as access

    allowed = ctx.grants.allows("student.view_restricted", access.campus(school_id, campus_id))
    return settings.reporting(ctx, school_id) if allowed else []


def template(ctx: Context, school_id: UUID, campus_id: UUID) -> bytes:
    offered = reporting(ctx, school_id, campus_id)
    columns = {**COLUMNS, **{k: REPORTING[k] for k in offered}}
    notes = [
        ["Column", "Required", "How to fill it in"],
        *([h, "Yes" if k in REQUIRED else "No", _hint(k)] for k, h in columns.items()),
        [],
        ["Example", "Kavya Example", "2015-06-21", "Female"],
        ["Up to 5,000 students in one file. Do not use formulas."],
        ["Do not enter real students before your organization has approved it."],
        ["Do not enter Aadhaar numbers or medical details."],
    ]
    return spreadsheet.write("Students", list(columns.values()), [], ("How to fill in", notes))


RELATION_HINT = "Mother, father, grandparent, sibling, relative, legal guardian or other"


def _hint(column: str) -> str:
    return {
        "born_on": "A date, such as 2015-06-21 or 21/06/2015",
        "joined_on": "A date, such as 2024-04-01 or 01/04/2024",
        "gender": "Female, male, other or not stated",
        "number": "Leave empty to give the next number",
        "class": "As in academic setup. With several boards, write the board too: Class 8, CBSE",
        "section": "As in academic setup",
        "roll_number": "A number from 1 to 9999",
        "combination": "As in academic setup",
        "optional_subjects": "Separated by commas",
        "guardian1_relation": RELATION_HINT,
        "guardian2_relation": "Needed when guardian 2 has a name",
        "guardian1_phone": "A student without a phone number is listed as incomplete",
    }.get(column, "")


# Reading one cell


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return " ".join(str(value).split())


def _date(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    for pattern in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(_text(value), pattern).date()
        except ValueError:
            continue
    return None


class Reader:
    def __init__(self, ctx: Context, school_id: UUID, campus_id: UUID, year: YearInfo) -> None:
        self.ctx, self.school_id, self.campus_id, self.year = ctx, school_id, campus_id, year
        self.today = academics.today(ctx)
        self.checked = Checked()
        self.sections = [
            x
            for x in academics.section_ids(ctx, year.id).values()
            if x.campus_id == campus_id and x.active
        ]
        self.offered = academics.subjects(ctx, {x.year_class_id for x in self.sections})

    def read(self, data: bytes) -> Checked:
        try:
            rows = spreadsheet.read(data, MAX_ROWS)
        except AppError as error:
            self.checked.problem(0, None, error.fields.get("file", "unreadable"))
            return self.checked
        columns = self._columns(rows[0][1] if rows else [])
        if self.checked.problems:
            return self.checked
        if len(rows) < 2:
            self.checked.problem(0, None, "no_students")
            return self.checked
        for number, cells in rows[1:]:
            self._row(number, {c: cells[i] for i, c in columns.items() if i < len(cells)})
        self._against_records()
        self._inside_file()
        self._guardians()
        self.checked.problems.sort(key=lambda p: p["row"])
        return self.checked

    def _columns(self, headings: Sequence[Any]) -> dict[int, str]:
        allowed = reporting(self.ctx, self.school_id, self.campus_id)
        known = {**COLUMNS, **{k: REPORTING[k] for k in allowed}}
        by_name = {rules.search_form(h): k for k, h in known.items()}
        found: dict[int, str] = {}
        for i, heading in enumerate(headings):
            text = rules.search_form(_text(heading))
            if not text:
                continue
            if text not in by_name or by_name[text] in found.values():
                self.checked.problems.append(
                    {"row": 0, "column": _text(heading)[:60], "code": "unknown_column"}
                )
            else:
                found[i] = by_name[text]
        for column in sorted(REQUIRED - set(found.values())):
            self.checked.problem(0, column, "missing_column")
        return found

    def _row(self, number: int, cells: dict[str, Any]) -> None:
        before = len(self.checked.problems)

        def bad(column: str, code: str) -> None:
            self.checked.problem(number, column, code)

        values: dict[str, Any] = {}
        for column, cell in cells.items():
            text = _text(cell)
            if not text:
                if column in REQUIRED:
                    bad(column, "required")
            elif len(text) > LIMITS.get(column, 500):
                bad(column, "too_long")
            else:
                values[column] = text
        for column in ("born_on", "joined_on"):
            if column in values:
                values[column] = _date(cells[column])
                if values[column] is None:
                    bad(column, "invalid_date")
        born, joined = values.get("born_on"), values.get("joined_on")
        if born and (born >= self.today or self.today.year - born.year > rules.MAX_AGE_YEARS):
            bad("born_on", "invalid_date")
        if joined and born and joined <= born:
            bad("joined_on", "invalid_date")
        if "gender" in values:
            values["gender"] = GENDERS.get(rules.search_form(values["gender"]))
            if values["gender"] is None:
                bad("gender", "unknown")
        if "roll_number" in values:
            roll = values["roll_number"]
            if roll.isdigit() and 1 <= int(roll) <= 9999:
                values["roll_number"] = int(roll)
            else:
                bad("roll_number", "invalid")
        row = Row(number, values, self._people(values, bad))
        self._place(row, bad)
        if len(self.checked.problems) == before:
            self.checked.rows.append(row)

    def _people(self, values: dict[str, Any], bad: Callable[[str, str], None]) -> list[Person]:
        people = []
        for prefix in ("guardian1", "guardian2"):
            name, relation = values.get(f"{prefix}_name"), values.get(f"{prefix}_relation")
            phone, email = values.get(f"{prefix}_phone"), values.get(f"{prefix}_email")
            if not name:
                if relation or phone or email:
                    bad(f"{prefix}_name", "required")
                continue
            if not relation:
                if prefix == "guardian2":
                    bad(f"{prefix}_relation", "required")
                continue
            known = RELATIONS.get(rules.search_form(relation).replace("_", " "))
            if known is None:
                bad(f"{prefix}_relation", "unknown")
            number = rules.phone(phone) if phone else None
            if phone and number is None:
                bad(f"{prefix}_phone", "invalid_phone")
            if email and ("@" not in email or " " in email):
                bad(f"{prefix}_email", "invalid")
            people.append(Person(name, known or "other", number, email))
        return people

    def _place(self, row: Row, bad: Callable[[str, str], None]) -> None:
        values = row.values
        if not values.get("class"):
            for column in ("section", "roll_number", "combination", "optional_subjects"):
                if values.get(column):
                    bad("class", "required")
                    return
            return
        name = rules.search_form(values["class"])
        found = [
            x
            for x in self.sections
            if name
            in (
                rules.search_form(x.class_name),
                rules.search_form(f"{x.class_name}, {x.board_name}"),
            )
        ]
        if not found:
            return bad("class", "unknown")
        if len({x.class_id for x in found}) > 1:
            return bad("class", "several_boards")
        section = values.get("section")
        if section:
            form = rules.search_form(section)
            found = [x for x in found if rules.search_form(x.name or "") == form]
            if not found:
                return bad("section", "unknown")
        elif len(found) > 1:
            return bad("section", "required")
        row.section = found[0]
        joined = values.get("joined_on")
        if joined and joined > self.year.ends_on:
            bad("joined_on", "after_year")
        self._subjects(row, bad)

    def _subjects(self, row: Row, bad: Callable[[str, str], None]) -> None:
        assert row.section is not None  # noqa: S101
        offered = self.offered[row.section.year_class_id]
        if name := row.values.get("combination"):
            combinations = {rules.search_form(n): i for i, n in offered.combinations}
            row.combination_id = combinations.get(rules.search_form(name))
            if row.combination_id is None:
                bad("combination", "unknown")
        subjects = {rules.search_form(n): i for i, n in offered.optional}
        for name in str(row.values.get("optional_subjects") or "").split(","):
            if form := rules.search_form(name):
                if form not in subjects:
                    return bad("optional_subjects", "unknown")
                if subjects[form] not in row.subject_ids:
                    row.subject_ids.append(subjects[form])

    # Comparing with what is stored, and with the other rows

    def _against_records(self) -> None:
        """Rows of students who already exist are left out. Their records never change."""
        db, rows = self.ctx.db, self.checked.rows
        keys = [rules.number_key(r.values["number"]) for r in rows if r.values.get("number")]
        used = set(
            db.scalars(
                select(AdmissionNumber.key).where(
                    AdmissionNumber.school_id == self.school_id, AdmissionNumber.key.in_(keys)
                )
            )
        )
        same = [(rules.search_form(r.values["full_name"]), r.values["born_on"]) for r in rows]
        known = {
            (name, born_on)
            for name, born_on in db.execute(
                select(Student.search_name, Student.born_on).where(
                    tuple_(Student.search_name, Student.born_on).in_(same)
                )
            )
        }
        kept = []
        for row, person in zip(rows, same, strict=True):
            number = row.values.get("number")
            if person in known or (number and rules.number_key(number) in used):
                self.checked.left_out.append(row.number)
            else:
                kept.append(row)
        self.checked.rows = kept

    def _inside_file(self) -> None:
        rows = self.checked.rows
        people = Counter(
            (rules.search_form(r.values["full_name"]), r.values["born_on"]) for r in rows
        )
        numbers = Counter(
            rules.number_key(r.values["number"]) for r in rows if r.values.get("number")
        )
        ids = {r.section.id for r in rows if r.section}
        taken = Counter(
            (section_id, number)
            for section_id, number in self.ctx.db.execute(
                select(Enrolment.section_id, Enrolment.roll_number).where(
                    Enrolment.section_id.in_(ids), Enrolment.roll_number.is_not(None)
                )
            )
        )
        for r in rows:
            if r.section and r.values.get("roll_number"):
                taken[(r.section.id, r.values["roll_number"])] += 1
        for r in rows:
            person = (rules.search_form(r.values["full_name"]), r.values["born_on"])
            if people[person] > 1:
                self.checked.problem(r.number, "full_name", "listed_twice")
            number = r.values.get("number")
            if number and numbers[rules.number_key(number)] > 1:
                self.checked.problem(r.number, "number", "listed_twice")
            roll = r.values.get("roll_number")
            if r.section and roll and taken[(r.section.id, roll)] > 1:
                self.checked.problem(r.number, "roll_number", "listed_twice")

    def _guardians(self) -> None:
        """Proposed matches: the same name and phone number in several rows, or on record."""
        written: dict[str, list[tuple[int, Person]]] = defaultdict(list)
        for row in self.checked.rows:
            for person in row.guardians:
                if person.key:
                    written[person.key].append((row.number, person))
        phones = {found[0][1].phone for found in written.values()}
        stored = self.ctx.db.execute(
            select(Guardian.id, Guardian.full_name, Guardian.phone, GuardianLink.student_id)
            .join(GuardianLink, GuardianLink.guardian_id == Guardian.id)
            .where(Guardian.phone.in_(phones))
        ).all()
        # A guardian of children out of sight is not mentioned, and not joined.
        seen = visibility.many(self.ctx, {student_id for *_, student_id in stored})
        for guardian_id, name, phone, student_id in stored:
            key = Person(name, "other", phone, None).key
            if key in written and student_id in seen and seen[student_id].contacts:
                self.checked.existing[key] = guardian_id
        for key, found in written.items():
            if len(found) > 1 or key in self.checked.existing:
                self.checked.shared[key] = {
                    "key": key,
                    "full_name": found[0][1].name,
                    "phone": found[0][1].phone,
                    "rows": sorted({number for number, _ in found}),
                    "existing": key in self.checked.existing,
                }
