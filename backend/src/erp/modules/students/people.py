"""Adding and changing students (FR-001 to FR-005)."""

from datetime import date
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import delete, select

from erp.adapters import malware, pictures, storage
from erp.core import jobs
from erp.core.errors import AppError, conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.audit.public import changes
from erp.modules.students import (
    admissions,
    describe,
    guardians,
    places,
    rules,
    settings,
    visibility,
)
from erp.modules.students import schemas as s
from erp.modules.students.models import (
    Admission,
    Consent,
    Enrolment,
    GuardianLink,
    RestrictedDetails,
    Student,
    StudentDocument,
)

MAX_PHOTO = 5 * 1024 * 1024
PERSONAL = ("born_on", "gender", "address", "mother_tongue", "nationality", "previous_school")
OPTIONAL = ("address", "mother_tongue", "nationality", "previous_school")


def values_of(row: Student) -> dict[str, Any]:
    return {"name": row.full_name, **{f: getattr(row, f) for f in PERSONAL}}


def view(ctx: Context, student_id: UUID) -> Any:
    return describe.student(ctx, visibility.see(ctx, student_id))


def _same(ctx: Context, full_name: str, born_on: date) -> list[UUID]:
    """Students of the whole organization with this name and date of birth."""
    query = select(Student.id).where(
        Student.born_on == born_on, Student.search_name == rules.search_form(full_name)
    )
    return list(ctx.db.scalars(query))


def check_duplicates(ctx: Context, school_id: UUID, body: s.DuplicateCheck) -> Any:
    """Tells nothing about students out of sight, except that there may be one (FR-004)."""
    settings.view_school(ctx, school_id, "student.manage")
    found = _same(ctx, body.full_name, body.born_on)
    seen = visibility.many(ctx, found)
    return {
        "students": describe.summaries(ctx, seen.values()),
        "others": len(seen) < len(found),
    }


def new_student(ctx: Context, values: dict[str, Any]) -> Student:
    rules.check_birth(values["born_on"], academics.today(ctx))
    row = Student(
        id=uuid7(),
        organization_id=ctx.organization.id,
        full_name=values["full_name"],
        search_name=rules.search_form(values["full_name"]),
        born_on=values["born_on"],
        gender=values["gender"],
        version=1,
        **{f: values.get(f) for f in OPTIONAL},
    )
    ctx.db.add(row)
    ctx.db.flush()
    return row


def add(ctx: Context, school_id: UUID, body: s.StudentCreate) -> Any:
    settings.view_school(ctx, school_id, "student.manage")
    if visibility.campus_scope(ctx, body.campus_id, "student.manage", "campus_id") != school_id:
        raise invalid("campus_id", "unknown")
    guardians.check_wanted(body.guardians)
    section = None
    if body.section_id:  # locks the academic setup first, as every other change of places does
        section = academics.change_section(ctx, body.section_id, "student.enrol")
        if section.campus_id != body.campus_id:
            raise invalid("section_id", "unknown")
    if not body.confirm_duplicate and _same(ctx, body.full_name, body.born_on):
        raise conflict("possible_duplicate")
    student = new_student(ctx, body.model_dump())
    admission = admissions.new_admission(
        ctx, student.id, school_id, body.campus_id, body.joined_on, body.admission_number
    )
    seen = visibility.see(ctx, student.id)
    new = {**values_of(student), "number": admission.number, "joined_on": admission.joined_on}
    visibility.record(ctx, seen, "student.created", new=new)
    guardians.add_all(ctx, seen, body.guardians)
    if section:
        first = max(body.joined_on, section.year.starts_on)
        places.place(ctx, section, [seen], first, over_capacity=True)
    return view(ctx, student.id)


def update(ctx: Context, student_id: UUID, body: s.StudentUpdate) -> Any:
    seen = visibility.change(ctx, student_id, "student.manage")
    row = seen.student
    if row.version != body.version:
        raise conflict("changed")
    values = s.given(body, *OPTIONAL)
    identity = [f for f in rules.IDENTITY if f in values and values[f] != getattr(row, f)]
    if identity and not body.reason:
        raise AppError(422, "reason_required", fields={"reason": "required"})
    if "born_on" in values:
        rules.check_birth(values["born_on"], academics.today(ctx))
    before = values_of(row)
    for key, value in values.items():
        setattr(row, key, value)
    row.search_name = rules.search_form(row.full_name)
    row.version += 1
    ctx.db.flush()
    old, new = changes(before, values_of(row))
    if new:
        reason = {"reason": body.reason} if body.reason else {}
        visibility.record(ctx, seen, "student.updated", old=old, new={**new, **reason})
    return view(ctx, student_id)


def remove(ctx: Context, student_id: UUID) -> None:
    """Only a record made by mistake: never placed in a class, and never at another school."""
    seen = visibility.change(ctx, student_id, "student.manage")
    placed = select(Enrolment.id).where(Enrolment.student_id == student_id).limit(1)
    stays = ctx.db.scalars(select(Admission.id).where(Admission.student_id == student_id)).all()
    if ctx.db.scalar(placed) or len(stays) > 1:
        raise conflict("in_use")
    old = {**values_of(seen.student), "number": seen.admission.number}
    visibility.record(ctx, seen, "student.deleted", old=old)
    known = list(
        ctx.db.scalars(
            select(GuardianLink.guardian_id).where(GuardianLink.student_id == student_id)
        )
    )
    keys = list(
        ctx.db.scalars(
            select(StudentDocument.file_key).where(StudentDocument.student_id == student_id)
        )
    )
    if seen.student.photo_file_key:
        keys.append(seen.student.photo_file_key)
    seen.admission.certificate_document_id = None
    ctx.db.flush()
    for table in (Consent, StudentDocument, GuardianLink, RestrictedDetails, Admission):
        ctx.db.execute(delete(table).where(table.student_id == student_id))
    ctx.db.execute(delete(Student).where(Student.id == student_id))
    guardians.delete_unused(ctx, known)
    delete_files(ctx, *keys)


def delete_files(ctx: Context, *keys: str) -> None:
    """After the change is saved, so that a failed save never loses a file."""
    if keys:
        jobs.enqueue(ctx.db, "delete_files", {"keys": list(keys)})


@jobs.handler("delete_files")
def _delete_files(db: Any, payload: dict[str, Any]) -> None:
    from erp.core.tenancy import current_organization

    for key in payload["keys"]:
        storage.delete(current_organization(db), key)


def read_photo(ctx: Context, student_id: UUID) -> bytes:
    seen = visibility.see(ctx, student_id)
    if not seen.student.photo_file_key or not seen.latest:
        raise not_found()
    return storage.read(ctx.organization.id, seen.student.photo_file_key)


def _replace_photo(ctx: Context, student_id: UUID, data: bytes | None) -> Student:
    seen = visibility.change(ctx, student_id, "student.manage")
    row, key = seen.student, None
    if data is not None:
        if len(data) > MAX_PHOTO:
            raise invalid("file", "too_large")
        malware.scan(data)
        picture = pictures.redraw(data, 512, "WEBP")
        key = storage.save(ctx.organization.id, "photo", "webp", picture)
    if row.photo_file_key:
        delete_files(ctx, row.photo_file_key)
    row.photo_file_key = key
    ctx.db.flush()
    new = {"photograph": "added" if key else "removed"}
    visibility.record(ctx, seen, "student.updated", new=new)
    return row


def set_photo(ctx: Context, student_id: UUID, data: bytes) -> Any:
    return {"photo": describe.photo(_replace_photo(ctx, student_id, data))}


def remove_photo(ctx: Context, student_id: UUID) -> None:
    _replace_photo(ctx, student_id, None)
