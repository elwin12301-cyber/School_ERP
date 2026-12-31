"""The privacy notice and consents (FR-031, research R14). Records are added, never changed."""

from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import select

from erp.core.errors import conflict, invalid, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.audit.public import Event, changes
from erp.modules.identity import public as identity
from erp.modules.students import schemas as s
from erp.modules.students import settings, visibility
from erp.modules.students.models import Admission, Consent, ConsentPurpose, Guardian, GuardianLink


def _values(row: ConsentPurpose) -> dict[str, Any]:
    return {f: getattr(row, f) for f in ("name", "description", "status")}


def _record(ctx: Context, action: str, row: ConsentPurpose, old: Any, new: Any) -> None:
    ctx.record(
        Event(
            f"consent_purpose.{action}",
            "success",
            "school",
            row.school_id,
            row.school_id,
            old=old,
            new=new,
        )
    )


def purposes(ctx: Context, school_id: UUID) -> Any:
    settings.view_school(ctx, school_id, "student.view_personal")
    query = select(ConsentPurpose).where(ConsentPurpose.school_id == school_id)
    return ctx.db.scalars(query.order_by(ConsentPurpose.name)).all()


def add_purpose(ctx: Context, school_id: UUID, body: s.ConsentPurposeCreate) -> Any:
    settings.require_school(ctx, school_id, "student.settings")
    row = ConsentPurpose(
        id=uuid7(),
        organization_id=ctx.organization.id,
        school_id=school_id,
        name=body.name,
        description=body.description,
        status="active",
        version=1,
    )
    ctx.db.add(row)
    ctx.db.flush()
    _record(ctx, "created", row, None, _values(row))
    return row


def update_purpose(ctx: Context, purpose_id: UUID, body: s.ConsentPurposeUpdate) -> Any:
    query = select(ConsentPurpose).where(ConsentPurpose.id == purpose_id)
    row = ctx.db.scalars(query.with_for_update()).one_or_none()
    if row is None:
        raise not_found()
    settings.require_school(ctx, row.school_id, "student.settings")
    if row.version != body.version:
        raise conflict("changed")
    before = _values(row)
    for key, value in s.given(body).items():
        setattr(row, key, value)
    row.version += 1
    ctx.db.flush()
    old, new = changes(before, _values(row))
    if new:
        _record(ctx, "updated", row, old, new)
    return row


def listing(ctx: Context, student_id: UUID) -> Any:
    seen = visibility.see(ctx, student_id)
    if not seen.personal:
        raise not_found()
    school_id = seen.admission.school_id
    rows = ctx.db.execute(
        select(Consent, ConsentPurpose.name)
        .join(Admission, Admission.id == Consent.admission_id)
        .outerjoin(ConsentPurpose, ConsentPurpose.id == Consent.purpose_id)
        .where(Consent.student_id == student_id, Admission.school_id == school_id)
        .order_by(Consent.on.desc(), Consent.id.desc())
    ).all()
    people = identity.get_users(ctx.db, {r.recorded_by for r, _ in rows})
    state: dict[UUID | None, str] = {}
    for row, _ in rows:
        state.setdefault(row.purpose_id, row.state)
    names: dict[UUID | None, str | None] = {None: None}
    query = select(ConsentPurpose).where(ConsentPurpose.school_id == school_id)
    for purpose in ctx.db.scalars(query.order_by(ConsentPurpose.name)):
        if purpose.status == "active" or purpose.id in state:
            names[purpose.id] = purpose.name
    return {
        "present": [
            {"purpose_id": i, "name": name, "state": state.get(i)} for i, name in names.items()
        ],
        "history": [
            {
                "id": r.id,
                "purpose_id": r.purpose_id,
                "purpose_name": name,
                "state": r.state,
                "guardian_name": r.guardian_name,
                "on": r.on,
                "method": r.method,
                "recorded_by": people[r.recorded_by].full_name,
                "recorded_at": r.recorded_at,
            }
            for r, name in rows
        ],
    }


def add(ctx: Context, student_id: UUID, body: s.ConsentCreate) -> Any:
    seen = visibility.change(ctx, student_id, "student.manage")
    if not seen.personal:
        raise not_found()
    if (body.purpose_id is None) != (body.state == "received"):
        raise invalid("state", "invalid")
    if body.on > academics.today(ctx):
        raise invalid("on", "in_future")
    name = None
    if body.purpose_id:
        name = ctx.db.scalar(
            select(ConsentPurpose.name).where(
                ConsentPurpose.id == body.purpose_id,
                ConsentPurpose.school_id == seen.admission.school_id,
            )
        )
        if name is None:
            raise invalid("purpose_id", "unknown")
    guardian = ctx.db.scalar(
        select(Guardian.full_name)
        .join(GuardianLink, GuardianLink.guardian_id == Guardian.id)
        .where(GuardianLink.student_id == student_id, Guardian.id == body.guardian_id)
    )
    if guardian is None:
        raise invalid("guardian_id", "unknown")
    ctx.db.add(
        Consent(
            id=uuid7(),
            organization_id=ctx.organization.id,
            student_id=student_id,
            admission_id=seen.admission.id,
            purpose_id=body.purpose_id,
            guardian_id=body.guardian_id,
            guardian_name=guardian,
            state=body.state,
            on=body.on,
            method=body.method,
            recorded_by=ctx.user.id,
        )
    )
    ctx.db.flush()
    new = {
        "purpose": name,
        "state": body.state,
        "on": body.on,
        "method": body.method,
        "guardian": guardian,
    }
    visibility.record(ctx, seen, "consent.recorded", new=new)
    return listing(ctx, student_id)
