"""Background steps of an import. Registered by the worker."""

from typing import Any
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from erp.core import jobs
from erp.core.request_context import Context, background_context
from erp.modules.access import public as access
from erp.modules.students import imports
from erp.modules.students.models import StudentImport


def _load(db: Session, payload: dict[str, Any]) -> StudentImport:
    query = select(StudentImport).where(StudentImport.id == UUID(payload["import_id"]))
    return db.scalars(query.with_for_update()).one()


def _allowed(ctx: Context, row: StudentImport) -> bool:
    """The person may have lost the permission since asking."""
    return ctx.grants.allows("student.import", access.campus(row.school_id, row.campus_id))


@jobs.handler("check_student_import")
def check(db: Session, payload: dict[str, Any]) -> None:
    row = _load(db, payload)
    if row.status != "checking":
        return
    ctx = background_context(db, row.started_by, "startImport")
    if not _allowed(ctx, row):
        return imports.finish(ctx, row, "failed")
    row.status = "ready"
    imports.read(ctx, row)
    row.version += 1


@jobs.handler("save_student_import")
def save(db: Session, payload: dict[str, Any]) -> None:
    row = _load(db, payload)
    if row.status != "saving" or row.confirmed_by is None:
        return
    ctx = background_context(db, row.confirmed_by, "confirmImport")
    if not _allowed(ctx, row):
        return imports.finish(ctx, row, "failed")
    imports.save(ctx, row)
    if row.status == "saved":
        jobs.enqueue(db, "refresh_statistics", {})


@jobs.handler("refresh_statistics")
def refresh_statistics(db: Session, _payload: dict[str, Any]) -> None:
    """Without this, searches just after a large import are planned as if the tables were empty."""
    db.execute(
        text(
            "ANALYZE students, guardians, guardian_links, admissions, admission_numbers, enrolments"
        )
    )


@jobs.given_up("check_student_import")
@jobs.given_up("save_student_import")
def give_up(db: Session, payload: dict[str, Any]) -> None:
    row = _load(db, payload)
    if row.status in ("checking", "saving"):
        imports.finish(background_context(db, row.started_by, "startImport"), row, "failed")


@jobs.handler("expire_student_import")
def expire(db: Session, payload: dict[str, Any]) -> None:
    row = _load(db, payload)
    if row.status in ("checking", "problems", "ready"):
        imports.finish(background_context(db, row.started_by, "startImport"), row, "expired")
