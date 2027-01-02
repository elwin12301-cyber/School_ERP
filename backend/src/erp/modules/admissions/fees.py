"""Application and admission fees (Story 6). The money itself is kept by `fees`."""

from typing import Any
from uuid import UUID

from sqlalchemy import or_, select

from erp.core import idempotency, paging
from erp.core.errors import conflict, not_found
from erp.core.request_context import Context
from erp.modules.academics import public as academics
from erp.modules.access import public as access
from erp.modules.admissions import applications, reach
from erp.modules.admissions import schemas as s
from erp.modules.admissions.models import Application, RoundClass
from erp.modules.audit.public import Event
from erp.modules.fees import public as fees
from erp.modules.students import public as students

# When each fee may be taken.
TAKEN_IN = {
    "application": ("received", "waiting_list", "offered", "accepted"),
    "admission": ("offered", "accepted"),
}


def _record(ctx: Context, action: str, row: Application, kind: str, **new: Any) -> None:
    ctx.record(
        Event(
            action, "success", "application", row.id, row.school_id, row.campus_id,
            new={"number": row.number, "kind": kind, **new},
        )
    )  # fmt: skip


def price(ctx: Context, row: Application, kind: str) -> tuple[int, str]:
    """The notified fee, if this child is asked for it now."""
    asked = ctx.db.get_one(RoundClass, row.round_class_id)
    amount = asked.application_fee if kind == "application" else asked.admission_fee
    name = asked.application_fee_name if kind == "application" else asked.admission_fee_name
    # A child allotted by the state is not asked for a fee (FR-020).
    if not amount or row.source == "state" or row.status not in TAKEN_IN[kind]:
        raise conflict("status_conflict")
    paid = fees.applicants.money_of(ctx, [row.id])[row.id]
    if any(m["kind"] == kind and m["amount"] > m["refunded"] for m in paid):
        raise conflict("already_paid")
    return amount, name or ""


def applicant(ctx: Context, row: Application) -> fees.applicants.Applicant:
    asked = ctx.db.get_one(RoundClass, row.round_class_id)
    return fees.applicants.Applicant(
        application_id=row.id,
        school_id=row.school_id,
        campus_id=row.campus_id,
        number=row.number,
        full_name=row.full_name or "",
        class_name=academics.class_names(ctx, row.school_id).get(asked.class_id, ""),
    )


def take(ctx: Context, application_id: UUID, key: str | None, body: s.TakeFee) -> dict[str, Any]:
    row = applications.find(ctx, application_id, lock=True)
    reach.change_campus(ctx, row.school_id, row.campus_id, "admission.fee")
    sent = {"application": str(application_id), **body.model_dump(mode="json")}
    if earlier := idempotency.previous(ctx.db, "takeApplicantFee", key, sent):
        return fees.applicants.receipt(fees.applicants.find(ctx, earlier))
    amount, name = price(ctx, row, body.kind)
    if body.expected != amount:
        raise conflict("changed")
    money = fees.applicants.take(
        ctx, applicant(ctx, row), body.kind, name, amount, body.method, body.reference
    )
    idempotency.remember(ctx.db, "takeApplicantFee", key, sent, money.id)
    _record(ctx, "applicant_fee.collected", row, body.kind)
    return fees.applicants.receipt(money)


def _money(ctx: Context, money_id: UUID, code: str) -> tuple[Any, Application]:
    money = fees.applicants.find(ctx, money_id)
    row = applications.find(ctx, money.application_id, lock=True)
    reach.change_campus(ctx, row.school_id, row.campus_id, code)
    return money, row


def receipt(ctx: Context, money_id: UUID) -> dict[str, Any]:
    money = fees.applicants.find(ctx, money_id)
    row = applications.find(ctx, money.application_id)
    if not reach.sees_campus(ctx, "admission.fee", row.school_id, row.campus_id):
        raise not_found()
    return fees.applicants.receipt(money)


def my_receipt(ctx: Context, money_id: UUID) -> dict[str, Any]:
    money = fees.applicants.find(ctx, money_id)
    if money.application_id != ctx.applicant_id:
        raise not_found()
    return fees.applicants.receipt(money)


def ask_refund(ctx: Context, money_id: UUID, body: s.RefundAsk) -> dict[str, Any]:
    money, row = _money(ctx, money_id, "fee.request")
    if money.kind == "admission" and row.status == "admitted":
        # The money is now in the student's account, and is returned there.
        raise conflict("already_admitted")
    refund = fees.applicants.ask_refund(ctx, money, body.amount, body.method, body.reason)
    _record(ctx, "applicant_fee.refund_asked", row, money.kind, reason=body.reason)
    [result] = fees.applicants.described(ctx, [refund])
    return result


def decide_refund(ctx: Context, refund_id: UUID, body: s.RefundDecision) -> dict[str, Any]:
    refund, money = fees.applicants.refund_found(ctx, refund_id)
    _, row = _money(ctx, money.id, "fee.approve")
    fees.applicants.decide_refund(ctx, refund, body.approve, body.version, body.note)
    action = "applicant_fee.refunded" if body.approve else "applicant_fee.refund_refused"
    _record(ctx, action, row, money.kind, reason=body.note)
    [result] = fees.applicants.described(ctx, [refund])
    return result


def refunds(ctx: Context, school_id: UUID, status: str | None) -> list[dict[str, Any]]:
    reach.view(ctx, school_id, "fee.view")
    found = fees.applicants.refunds(ctx, school_id, status)
    return fees.applicants.described(ctx, found)


def listing(ctx: Context, school_id: UUID, q: str | None, cursor: str | None) -> dict[str, Any]:
    """Applications of classes that ask for a fee, with what was paid."""
    reach.view(ctx, school_id, "admission.fee")
    charged = select(RoundClass.id).where(
        RoundClass.school_id == school_id,
        or_(RoundClass.application_fee.is_not(None), RoundClass.admission_fee.is_not(None)),
    )
    query = select(Application).where(
        Application.school_id == school_id,
        Application.scrubbed_at.is_(None),
        Application.round_class_id.in_(charged),
    )
    scopes = ctx.grants.scopes("admission.fee")
    if access.ORGANIZATION not in scopes and access.school(school_id) not in scopes:
        query = query.where(Application.campus_id.in_([c.campus_id for c in scopes if c.campus_id]))
    if q:
        query = query.where(
            or_(
                Application.search_name.contains(students.search_form(q), autoescape=True),
                Application.number == q.strip().upper(),
            )
        )
    rows, following = paging.page(ctx.db, query, Application.id, cursor, 50)
    money = fees.applicants.money_of(ctx, [r.id for r in rows])
    names = academics.class_names(ctx, school_id)
    classes = {
        c.id: c
        for c in ctx.db.scalars(
            select(RoundClass).where(RoundClass.id.in_([r.round_class_id for r in rows]))
        )
    }
    items = [
        {
            "application_id": r.id,
            "number": r.number,
            "full_name": r.full_name,
            "class_name": names.get(classes[r.round_class_id].class_id, ""),
            "state": r.status,
            "money": money[r.id],
            "application_fee": classes[r.round_class_id].application_fee,
            "admission_fee": classes[r.round_class_id].admission_fee,
        }
        for r in rows
    ]
    return {"items": items, "next_cursor": following}
