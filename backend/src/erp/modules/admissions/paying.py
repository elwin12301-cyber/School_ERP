"""What online payment needs of an application (research R5)."""

from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select

from erp.core.errors import not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.admissions import fees as asking
from erp.modules.admissions.models import Application, RoundClass
from erp.modules.fees import public as fees


@dataclass(frozen=True)
class Payee:
    application_id: UUID
    school_id: UUID


def _row(ctx: Context, application_id: UUID | None, *, lock: bool = False) -> Application:
    """No permission is asked: the family's own session, or the provider's answer."""
    query = select(Application).where(Application.id == application_id)
    if lock:
        query = query.with_for_update()
    row = ctx.db.scalars(query).one_or_none()
    if row is None:
        raise not_found()
    return row


def mine(ctx: Context) -> Payee:
    """The application of this family, held until the end of the work."""
    row = _row(ctx, ctx.applicant_id, lock=True)
    if row.scrubbed_at:
        raise not_found()
    return Payee(row.id, row.school_id)


def lock(ctx: Context, application_id: UUID) -> None:
    _row(ctx, application_id, lock=True)


def price(ctx: Context, application_id: UUID, kind: str) -> int:
    amount, _ = asking.price(ctx, _row(ctx, application_id), kind)
    return amount


def enter(
    ctx: Context, application_id: UUID, kind: str, amount: int, reference: str, paid_at: datetime
) -> UUID:
    """A confirmed payment, whatever became of the application. It takes no seat (FR-028)."""
    row = _row(ctx, application_id, lock=True)
    asked = ctx.db.get_one(RoundClass, row.round_class_id)
    name = asked.application_fee_name if kind == "application" else asked.admission_fee_name
    money = fees.applicants.take_online(
        ctx, asking.applicant(ctx, row), kind, name or "", amount, reference
    )
    asking.record(ctx, "applicant_fee.collected", row, kind, amount=amount, method="online")
    return money.id


def settle_late(ctx: Context, application_id: UUID, money_id: UUID) -> None:
    """An admission fee of a child who is already a student goes into their account."""
    row = _row(ctx, application_id)
    money = fees.applicants.find(ctx, money_id)
    if money.kind == "admission" and row.status == "admitted" and row.student_id:
        fees.applicants.carry_one(ctx, money, row.student_id, row.campus_id)


def names(ctx: Context, school_id: UUID, ids: Collection[UUID]) -> dict[UUID, tuple[str, str]]:
    """The child's name and class of each application."""
    if not ids:
        return {}
    classes = academics.class_names(ctx, school_id)
    query = (
        select(Application.id, Application.full_name, RoundClass.class_id)
        .join(RoundClass, RoundClass.id == Application.round_class_id)
        .where(Application.id.in_(ids), Application.school_id == school_id)
    )
    return {i: (name or "", classes.get(c, "")) for i, name, c in ctx.db.execute(query)}


def record(ctx: Context, application_id: UUID, action: str, kind: str, **new: Any) -> None:
    asking.record(ctx, action, _row(ctx, application_id), kind, **new)
