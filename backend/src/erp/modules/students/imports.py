"""Loading students from a file (Story 4, research R11).

The file is checked in the background and saved in the background, in one transaction. Its status
decides what may happen next, so nothing can be saved twice.
"""

from datetime import timedelta
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import select

from erp.adapters import malware, spreadsheet, storage
from erp.core import clock, jobs
from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.access import public as access
from erp.modules.audit.public import Event, record_all
from erp.modules.identity import public as identity
from erp.modules.students import admissions, import_file, people, rules, settings, visibility
from erp.modules.students import schemas as s
from erp.modules.students.import_file import Checked, Person, Reader, Row
from erp.modules.students.models import (
    Admission,
    AdmissionNumber,
    ChosenSubject,
    Enrolment,
    Guardian,
    GuardianLink,
    RestrictedDetails,
    Student,
    StudentImport,
    SubjectChoice,
)

KEPT = timedelta(hours=24)
SHOWN_PROBLEMS = 500


def _described(ctx: Context, rows: list[StudentImport]) -> list[dict[str, Any]]:
    names = identity.get_users(ctx.db, {r.started_by for r in rows})
    fields = ("id", "campus_id", "year_id", "file_name", "status", "created_at", "version")
    return [
        {
            **{f: getattr(r, f) for f in fields},
            **{f: r.counts.get(f) for f in ("rows", "students", "guardians", "places")},
            "problem_count": r.counts.get("problems"),
            "problems": r.result.get("problems", []),
            "left_out": r.result.get("left_out", []),
            "shared_guardians": r.result.get("shared", []),
            "started_by": names[r.started_by].full_name,
        }
        for r in rows
    ]


def template(ctx: Context, campus_id: UUID) -> bytes:
    school_id = visibility.campus_scope(ctx, campus_id, "student.import")
    return import_file.template(ctx, school_id, campus_id)


def listing(ctx: Context, campus_id: UUID) -> Any:
    visibility.campus_scope(ctx, campus_id, "student.import")
    query = select(StudentImport).where(StudentImport.campus_id == campus_id)
    rows = ctx.db.scalars(query.order_by(StudentImport.id.desc()).limit(20)).all()
    return _described(ctx, list(rows))


def start(ctx: Context, campus_id: UUID, year_id: UUID, name: str, data: bytes) -> Any:
    school_id = visibility.campus_scope(ctx, campus_id, "student.import")
    year = academics.find_year(ctx, year_id)
    if year.school_id != school_id:
        raise invalid("year_id", "unknown")
    if year.status == "closed":
        raise conflict("year_closed")
    if len(data) > spreadsheet.MAX_BYTES:
        raise spreadsheet.refused("too_large")
    malware.scan(data)
    spreadsheet.check(data)
    row = StudentImport(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=school_id,
        campus_id=campus_id,
        year_id=year_id,
        file_name=name[:200] or "students.xlsx",
        file_key=storage.save(ctx.organization.id, "import", "xlsx", data),
        status="checking",
        counts={},
        result={},
        separate={},
        started_by=ctx.user.id,
        version=1,
    )
    ctx.db.add(row)
    ctx.db.flush()
    payload = {"import_id": str(row.id)}
    jobs.enqueue(ctx.db, "check_student_import", payload)
    jobs.enqueue(ctx.db, "expire_student_import", payload, after=clock.now() + KEPT)
    _record(ctx, row, "started", {"year": year.name, "file": row.file_name})
    ctx.db.refresh(row)
    return _described(ctx, [row])[0]


def _record(ctx: Context, row: StudentImport, action: str, new: dict[str, Any]) -> None:
    ctx.record(
        Event(
            f"student_import.{action}",
            "success",
            "student_import",
            row.id,
            row.school_id,
            row.campus_id,
            new=new,
        )
    )


def _find(ctx: Context, import_id: UUID, *, lock: bool = False) -> StudentImport:
    query = select(StudentImport).where(StudentImport.id == import_id)
    row = ctx.db.scalars(query.with_for_update() if lock else query).one_or_none()
    if row is None:
        raise not_found()
    if not ctx.grants.allows("student.import", access.campus(row.school_id, row.campus_id)):
        raise not_found()
    return row


def view(ctx: Context, import_id: UUID) -> Any:
    return _described(ctx, [_find(ctx, import_id)])[0]


def confirm(ctx: Context, import_id: UUID, body: s.ImportConfirm) -> Any:
    row = _find(ctx, import_id, lock=True)
    visibility.require_open(ctx, row.school_id, row.campus_id)
    if row.status != "ready":
        raise conflict("status_conflict")
    if row.version != body.version:
        raise conflict("changed")
    known = {g["key"] for g in row.result.get("shared", [])}
    if not set(body.separate) <= known:
        raise invalid("separate", "unknown")
    row.status, row.confirmed_by = "saving", ctx.user.id
    row.separate = {"keys": list(body.separate)}
    row.version += 1
    ctx.db.flush()
    jobs.enqueue(ctx.db, "save_student_import", {"import_id": str(row.id)})
    return _described(ctx, [row])[0]


def cancel(ctx: Context, import_id: UUID) -> None:
    row = _find(ctx, import_id, lock=True)
    if row.status not in ("checking", "problems", "ready"):
        raise conflict("status_conflict")
    finish(ctx, row, "cancelled")
    _record(ctx, row, "cancelled", {"year": academics.find_year(ctx, row.year_id).name})


def finish(ctx: Context, row: StudentImport, status: str) -> None:
    """Nothing taken from the file is kept, except the counts (FR-024)."""
    row.status = status
    row.version += 1
    row.result = {}
    row.separate = {}
    if row.file_key:
        people.delete_files(ctx, row.file_key)
        row.file_key = None
    ctx.db.flush()


# In the background


def read(ctx: Context, row: StudentImport) -> Checked:
    if row.file_key is None:
        raise not_found()
    data = storage.read(ctx.organization.id, row.file_key)
    year = academics.find_year(ctx, row.year_id)
    checked = Reader(ctx, row.school_id, row.campus_id, year).read(data)
    row.counts = {
        "rows": len(checked.rows) + len(checked.left_out) + _problem_rows(checked),
        "students": len(checked.rows),
        "guardians": _guardian_count(checked, set()),
        "places": sum(r.section is not None for r in checked.rows),
        "problems": len(checked.problems),
    }
    row.result = {
        "problems": checked.problems[:SHOWN_PROBLEMS],
        "left_out": checked.left_out,
        "shared": list(checked.shared.values()),
    }
    if checked.problems:
        row.status = "problems"
    elif not checked.rows:
        row.status = "problems"
        problem = {"row": 0, "column": None, "code": "no_new_students"}
        row.result = {**row.result, "problems": [problem]}
        row.counts = {**row.counts, "problems": 1}
    return checked


def _problem_rows(checked: Checked) -> int:
    kept = {r.number for r in checked.rows}
    return len({p["row"] for p in checked.problems} - kept - {0})


def _guardian_count(checked: Checked, separate: set[str]) -> int:
    keys, alone = set(), 0
    for row in checked.rows:
        for person in row.guardians:
            if person.key and person.key not in separate:
                keys.add(person.key)
            else:
                alone += 1
    return len(keys) + alone


def save(ctx: Context, row: StudentImport) -> None:
    """Everything, or nothing: any error undoes the whole transaction."""
    visibility.require_open(ctx, row.school_id, row.campus_id)
    year = academics.change_year(ctx, row.year_id)
    admissions.lock_numbers(ctx, row.school_id)
    checked = read(ctx, row)
    if row.status == "problems":  # something changed since the file was checked
        row.version += 1
        return
    separate = set(row.separate.get("keys", []))
    row.counts = {**row.counts, "guardians": _guardian_count(checked, separate)}
    writer = _Writer(ctx, row, separate, checked.existing)
    numbers = _numbers(ctx, row, checked.rows)
    for item, number in zip(checked.rows, numbers, strict=True):
        writer.student(item, number, year)
    writer.flush()
    counts = {k: row.counts[k] for k in ("students", "guardians", "places")}
    _record(ctx, row, "saved", {"year": year.name, **counts})
    finish(ctx, row, "saved")


def _numbers(ctx: Context, row: StudentImport, items: list[Row]) -> list[str]:
    """Numbers as written, or the next free ones. The caller holds the lock."""
    found = settings.of(ctx, row.school_id)
    used = set(
        ctx.db.scalars(
            select(AdmissionNumber.key).where(AdmissionNumber.school_id == row.school_id)
        )
    )
    used |= {rules.number_key(i.values["number"]) for i in items if i.values.get("number")}
    result, position = [], found.next_number
    for item in items:
        number = item.values.get("number")
        while not number:
            proposed = rules.format_number(
                found.number_prefix, found.number_digits, position, item.values["joined_on"]
            )
            position += 1
            if rules.number_key(proposed) not in used:
                number = proposed
        used.add(rules.number_key(number))
        result.append(number)
    if position != found.next_number:
        found.next_number = position
        ctx.db.add(found)
    return result


class _Writer:
    """Adds rows table by table, because thousands of single statements would take minutes."""

    ORDER = (
        AdmissionNumber,
        Student,
        Guardian,
        GuardianLink,
        RestrictedDetails,
        Admission,
        Enrolment,
        SubjectChoice,
        ChosenSubject,
    )

    def __init__(
        self, ctx: Context, row: StudentImport, separate: set[str], existing: dict[str, UUID]
    ) -> None:
        self.ctx, self.row, self.separate = ctx, row, separate
        self.known = {k: i for k, i in existing.items() if k not in separate}
        self.rows: dict[Any, list[Any]] = {table: [] for table in self.ORDER}
        self.events: list[Event] = []

    def _add(self, table: Any, **values: Any) -> UUID:
        id_ = uuid7()
        if "id" in table.__table__.c:
            values["id"] = id_
        self.rows[table].append(table(organization_id=self.ctx.organization.id, **values))
        return id_

    def flush(self) -> None:
        for table in self.ORDER:
            self.ctx.db.add_all(self.rows[table])
            self.ctx.db.flush()
        record_all(self.ctx.db, self.ctx.actor, self.events)

    def _guardian(self, person: Person) -> UUID:
        key = person.key if person.key not in self.separate else None
        if key and key in self.known:
            return self.known[key]
        id_ = self._add(
            Guardian,
            full_name=person.name,
            search_name=rules.search_form(person.name),
            phone=person.phone,
            email=person.email,
            version=1,
        )
        if key:
            self.known[key] = id_
        return id_

    def student(self, item: Row, number: str, year: academics.YearInfo) -> None:
        v = item.values
        details = ("born_on", "gender", *people.OPTIONAL)
        student_id = self._add(
            Student,
            full_name=v["full_name"],
            search_name=rules.search_form(v["full_name"]),
            version=1,
            **{f: v.get(f) for f in details},
        )
        self._add(AdmissionNumber, school_id=self.row.school_id, key=rules.number_key(number))
        admission_id = self._add(
            Admission,
            student_id=student_id,
            school_id=self.row.school_id,
            campus_id=self.row.campus_id,
            number=number,
            number_key=rules.number_key(number),
            joined_on=v["joined_on"],
            latest=True,
            latest_in_school=True,
            version=1,
        )
        linked: set[UUID] = set()
        for person in item.guardians:
            guardian_id = self._guardian(person)
            if guardian_id not in linked:
                self._add(
                    GuardianLink,
                    student_id=student_id,
                    guardian_id=guardian_id,
                    relationship=person.relation,
                    is_main=not linked,
                    is_emergency=False,
                    version=1,
                )
            linked.add(guardian_id)
        restricted = {f: v[f] for f in settings.REPORTING if v.get(f)}
        if restricted:
            self._add(RestrictedDetails, student_id=student_id, version=1, **restricted)
        if item.section:
            self._place(item, student_id, admission_id, year)
        self.events.append(
            Event(
                "student.created",
                "success",
                "student",
                student_id,
                self.row.school_id,
                self.row.campus_id,
                new={"name": v["full_name"], "number": number, **{f: v.get(f) for f in details}},
                person=v["full_name"],
            )
        )

    def _place(
        self, item: Row, student_id: UUID, admission_id: UUID, year: academics.YearInfo
    ) -> None:
        section = item.section
        assert section is not None  # noqa: S101
        self._add(
            Enrolment,
            student_id=student_id,
            admission_id=admission_id,
            school_id=section.school_id,
            year_id=year.id,
            year_class_id=section.year_class_id,
            section_id=section.id,
            starts_on=max(item.values["joined_on"], year.starts_on),
            ends_on=year.ends_on,
            roll_number=item.values.get("roll_number"),
            version=1,
        )
        if item.combination_id or item.subject_ids:
            choice_id = self._add(
                SubjectChoice,
                student_id=student_id,
                year_class_id=section.year_class_id,
                combination_id=item.combination_id,
                version=1,
            )
            for subject_id in item.subject_ids:
                self._add(
                    ChosenSubject,
                    choice_id=choice_id,
                    class_subject_id=subject_id,
                    year_class_id=section.year_class_id,
                )
