"""Admission numbers, leaving, readmission, transfer and certificates (FR-002, FR-027 to FR-029)."""

from datetime import date
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import select, text

from erp.core.errors import AppError, conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.access import public as access
from erp.modules.audit.public import changes
from erp.modules.organizations import public as organizations
from erp.modules.students import describe, rules, settings, visibility
from erp.modules.students import schemas as s
from erp.modules.students.models import (
    Admission,
    AdmissionNumber,
    Enrolment,
    House,
    StudentDocument,
    StudentSettings,
)
from erp.modules.students.visibility import Seen


def _used(ctx: Context, school_id: UUID, keys: list[str]) -> set[str]:
    query = select(AdmissionNumber.key).where(
        AdmissionNumber.school_id == school_id, AdmissionNumber.key.in_(keys)
    )
    return set(ctx.db.scalars(query))


def _free(ctx: Context, found: StudentSettings, joined_on: date) -> tuple[int, str]:
    """The next number that was never used in the school, counted from the setting."""
    start = found.next_number
    while True:
        batch = {
            i: rules.format_number(found.number_prefix, found.number_digits, i, joined_on)
            for i in range(start, start + 200)
        }
        used = _used(ctx, found.school_id, [rules.number_key(n) for n in batch.values()])
        for i, number in batch.items():
            if rules.number_key(number) not in used:
                return i, number
        start += 200


def next_number(ctx: Context, school_id: UUID) -> Any:
    settings.view_school(ctx, school_id, "student.manage")
    _, number = _free(ctx, settings.of(ctx, school_id), academics.today(ctx))
    return {"number": number}


def lock_numbers(ctx: Context, school_id: UUID) -> None:
    ctx.db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"),
        {"k": f"admission-numbers:{school_id}"},
    )


def take_number(ctx: Context, school_id: UUID, wanted: str | None, joined_on: date) -> str:
    """Use a number for good. Without a wish, or with the proposed one, the next free number."""
    lock_numbers(ctx, school_id)
    found = settings.of(ctx, school_id)
    position, proposed = _free(ctx, found, joined_on)
    number = wanted or proposed
    key = rules.number_key(number)
    if key == rules.number_key(proposed):
        found.next_number = position + 1
        ctx.db.add(found)
    elif _used(ctx, school_id, [key]):
        raise conflict("number_used", admission_number="used")
    ctx.db.add(AdmissionNumber(organization_id=ctx.organization.id, school_id=school_id, key=key))
    ctx.db.flush()
    return number


def new_admission(
    ctx: Context,
    student_id: UUID,
    school_id: UUID,
    campus_id: UUID,
    joined_on: date,
    number: str | None,
) -> Admission:
    """The caller has checked the permission, and that no other admission overlaps."""
    number = take_number(ctx, school_id, number, joined_on)
    for earlier in ctx.db.scalars(select(Admission).where(Admission.student_id == student_id)):
        earlier.latest = False
        if earlier.school_id == school_id:
            earlier.latest_in_school = False
    ctx.db.flush()
    row = Admission(
        id=uuid7(),
        organization_id=ctx.organization.id,
        student_id=student_id,
        school_id=school_id,
        campus_id=campus_id,
        number=number,
        number_key=rules.number_key(number),
        joined_on=joined_on,
        latest=True,
        latest_in_school=True,
        version=1,
    )
    ctx.db.add(row)
    ctx.db.flush()
    return row


def _keep_identity(ctx: Context, seen: Seen) -> None:
    """What the earlier school may still see once another school takes over (research R1)."""
    for row in ctx.db.scalars(
        select(Admission).where(Admission.student_id == seen.student.id, Admission.latest)
    ):
        row.kept_name = seen.student.full_name
        row.kept_search_name = seen.student.search_name
        row.kept_born_on = seen.student.born_on
        row.kept_gender = seen.student.gender


def _check(row: Admission, version: int) -> None:
    if row.version != version:
        raise conflict("changed")
    row.version += 1


def _values(ctx: Context, row: Admission) -> dict[str, Any]:
    house = ctx.db.scalar(select(House.name).where(House.id == row.house_id))
    campus = organizations.campus_names(ctx.db, [row.campus_id]).get(row.campus_id)
    return {"number": row.number, "joined_on": row.joined_on, "house": house, "campus": campus}


def update(ctx: Context, admission_id: UUID, body: s.AdmissionUpdate) -> Any:
    seen, row = visibility.by_admission(ctx, admission_id, "student.manage")
    if not row.latest:
        raise conflict("status_conflict")
    before = _values(ctx, row)
    _check(row, body.version)
    values = s.given(body, "house_id")
    if "number" in values and rules.number_key(values["number"]) != row.number_key:
        if not body.reason:
            raise AppError(422, "reason_required", fields={"reason": "required"})
        row.number = take_number(ctx, row.school_id, values["number"], row.joined_on)
        row.number_key = rules.number_key(row.number)
    if "joined_on" in values:
        _check_joining(ctx, row, values["joined_on"])
        row.joined_on = values["joined_on"]
    if "campus_id" in values and values["campus_id"] != row.campus_id:
        school = visibility.campus_scope(ctx, values["campus_id"], "student.enrol", "campus_id")
        now = academics.today(ctx)
        if school != row.school_id:
            raise invalid("campus_id", "unknown")
        if (place := describe.present_places(ctx, [row.id], now).get(row.id)) and (
            place.starts_on <= now
        ):
            raise conflict("has_place")
        row.campus_id = values["campus_id"]
    if "house_id" in values:
        if values["house_id"]:
            house = select(House.id).where(
                House.id == values["house_id"],
                House.school_id == row.school_id,
                House.status == "active",
            )
            if ctx.db.scalar(house) is None:
                raise invalid("house_id", "unknown")
        row.house_id = values["house_id"]
    ctx.db.flush()
    old, new = changes(before, _values(ctx, row))
    if new:
        reason = {"reason": body.reason} if body.reason else {}
        visibility.record(ctx, seen, "admission.updated", old=old, new={**new, **reason})
    return describe.admission(ctx, row, restricted=seen.restricted)


def _check_joining(ctx: Context, row: Admission, joined_on: date) -> None:
    first = ctx.db.scalar(
        select(Enrolment.starts_on)
        .where(Enrolment.admission_id == row.id)
        .order_by(Enrolment.starts_on)
        .limit(1)
    )
    if (first and first < joined_on) or (row.last_day and row.last_day < joined_on):
        raise invalid("joined_on", "after_first_place")


def _open_years(ctx: Context, rows: list[Enrolment]) -> None:
    """Refuse if a closed year would have to change."""
    for year_id in {r.year_id for r in rows}:
        academics.change_year(ctx, year_id)


def end_admission(
    ctx: Context, seen: Seen, row: Admission, last_day: date, reason: str, note: str | None
) -> None:
    """End the stay and the place on the last day, and remove places that start later."""
    if row.last_day is not None:
        raise conflict("not_present")
    if last_day < row.joined_on:
        raise invalid("last_day", "before_first")
    affected = list(
        ctx.db.scalars(
            select(Enrolment).where(Enrolment.admission_id == row.id, Enrolment.ends_on > last_day)
        )
    )
    _open_years(ctx, affected)
    for place in affected:
        if place.starts_on > last_day:
            ctx.db.delete(place)
        else:
            place.ends_on = last_day
            place.version += 1
    row.last_day, row.leaving_reason, row.leaving_note = last_day, reason, note
    ctx.db.flush()
    new = {"last_day": last_day, "reason": reason, "note": note}
    visibility.record(ctx, seen, "admission.ended", new=new, admission=row)


def leave(ctx: Context, admission_id: UUID, body: s.Leaving) -> Any:
    academics.lock(ctx, _school_of(ctx, admission_id))
    seen, row = visibility.by_admission(ctx, admission_id, "student.enrol")
    _check(row, body.version)
    end_admission(ctx, seen, row, body.last_day, body.reason, body.note)
    return describe.admission(ctx, row, restricted=seen.restricted)


def _school_of(ctx: Context, admission_id: UUID) -> UUID:
    found = ctx.db.scalar(select(Admission.school_id).where(Admission.id == admission_id))
    if found is None:
        raise not_found()
    return found


def cancel_leaving(ctx: Context, admission_id: UUID, body: s.LeavingCancel) -> Any:
    academics.lock(ctx, _school_of(ctx, admission_id))
    seen, row = visibility.by_admission(ctx, admission_id, "student.enrol")
    _check(row, body.version)
    if row.last_day is None or not row.latest:
        raise conflict("status_conflict")
    if row.certificate_number:
        raise conflict("in_use")
    old = {"last_day": row.last_day, "reason": row.leaving_reason, "note": row.leaving_note}
    last = ctx.db.scalars(
        select(Enrolment).where(Enrolment.admission_id == row.id, Enrolment.ends_on == row.last_day)
    ).one_or_none()
    row.last_day = row.leaving_reason = row.leaving_note = None
    if last:
        year = academics.find_year(ctx, last.year_id)
        if year.status != "closed" and last.ends_on < year.ends_on:
            last.ends_on = year.ends_on
            last.version += 1
    ctx.db.flush()
    new = {"reason": body.reason}
    visibility.record(ctx, seen, "admission.leaving_cancelled", old=old, new=new, admission=row)
    return describe.admission(ctx, row, restricted=seen.restricted)


def readmit(ctx: Context, student_id: UUID, body: s.Readmission) -> Any:
    """A former student returns, with a new admission and the same record (FR-028)."""
    seen = visibility.see(ctx, student_id)
    school_id = visibility.campus_scope(ctx, body.campus_id, "student.enrol", "campus_id")
    seen = visibility.change(ctx, student_id, "student.enrol")
    last_day = seen.admission.last_day
    if last_day is None:
        raise conflict("status_conflict")
    if body.joined_on <= last_day:
        raise invalid("joined_on", "before_last_day")
    if school_id != seen.admission.school_id:
        _keep_identity(ctx, seen)
    row = new_admission(
        ctx, student_id, school_id, body.campus_id, body.joined_on, body.admission_number
    )
    return _joined(ctx, student_id, row)


def _joined(ctx: Context, student_id: UUID, row: Admission) -> Any:
    seen = visibility.see(ctx, student_id)
    new = {**_values(ctx, row), "school": ctx.grants.hierarchy.school_names[row.school_id]}
    visibility.record(ctx, seen, "admission.created", new=new, admission=row)
    return describe.student(ctx, seen)


def transfer(ctx: Context, student_id: UUID, body: s.SchoolTransfer) -> Any:
    """To another school of the organization, by someone with permission at both (FR-029)."""
    seen = visibility.see(ctx, student_id)
    school_id = visibility.campus_scope(ctx, body.campus_id, "student.enrol", "campus_id")
    access.require(ctx.grants, "student.enrol", seen.scope)
    if school_id == seen.admission.school_id:
        raise invalid("campus_id", "same_school")
    if body.joined_on <= body.last_day:
        raise invalid("joined_on", "before_last_day")
    if body.joined_on > academics.today(ctx):
        # Until the first day at the new school, the present one still needs the details.
        raise invalid("joined_on", "in_future")
    academics.lock(ctx, seen.admission.school_id)
    seen = visibility.change(ctx, student_id, "student.enrol")
    _check(seen.admission, body.version)
    end_admission(ctx, seen, seen.admission, body.last_day, "other_school", body.note)
    _keep_identity(ctx, seen)
    row = new_admission(
        ctx, student_id, school_id, body.campus_id, body.joined_on, body.admission_number
    )
    return _joined(ctx, student_id, row)


def set_certificate(ctx: Context, admission_id: UUID, body: s.TransferCertificateInput) -> Any:
    """A certificate that the school issued elsewhere. It is recorded, not created (FR-037)."""
    seen, row = visibility.by_admission(ctx, admission_id, "student.enrol")
    _check(row, body.version)
    if row.last_day is None:
        raise conflict("status_conflict")
    if body.issued_on > academics.today(ctx):
        raise invalid("issued_on", "in_future")
    if row.certificate_number and not body.reason:
        raise AppError(422, "reason_required", fields={"reason": "required"})
    if body.document_id:
        copy = select(StudentDocument.id).where(
            StudentDocument.id == body.document_id, StudentDocument.admission_id == row.id
        )
        if not seen.restricted or ctx.db.scalar(copy) is None:
            raise invalid("document_id", "unknown")

    def values() -> dict[str, Any]:
        return {
            "number": row.certificate_number,
            "issued_on": row.certificate_issued_on,
            "copy": bool(row.certificate_document_id),
        }

    before = values()
    key = rules.number_key(body.number)
    taken = select(Admission.id).where(
        Admission.school_id == row.school_id,
        Admission.certificate_key == key,
        Admission.id != row.id,
    )
    if ctx.db.scalar(taken):
        raise conflict("number_used", number="used")
    row.certificate_number, row.certificate_key = body.number, key
    row.certificate_issued_on = body.issued_on
    if "document_id" in body.model_fields_set:
        row.certificate_document_id = body.document_id
    ctx.db.flush()
    old, new = changes(before, values())
    if new:
        reason = {"reason": body.reason} if body.reason else {}
        visibility.record(
            ctx, seen, "admission.certificate", old=old, new={**new, **reason}, admission=row
        )
    return describe.admission(ctx, row, restricted=seen.restricted)
