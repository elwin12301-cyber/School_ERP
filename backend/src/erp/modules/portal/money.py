"""Dues and receipts as a guardian sees them (Story 3, FR-011, FR-012)."""

from typing import Any
from uuid import UUID

from erp.core.request_context import Context
from erp.modules.fees import public as fees
from erp.modules.payments import public as payments
from erp.modules.portal import reach
from erp.modules.portal import schemas as s


def view(ctx: Context, student_id: UUID) -> Any:
    child = reach.child_with_fees(ctx, student_id)
    found, online = fees.account_of(ctx, child), payments.state(ctx, child)
    checking = online.pop("being_checked")
    dues = [{**d, "being_checked": d["id"] in checking} for d in found["dues"]]
    return {**found, **online, "dues": dues}


def pay(ctx: Context, student_id: UUID, key: str, body: s.PaymentStart) -> Any:
    return payments.start(
        ctx,
        reach.child_with_fees(ctx, student_id),
        key,
        due_ids=body.due_ids,
        expected=body.expected,
        amount=body.amount,
        again=bool(body.again),
    )


def payment(ctx: Context, student_id: UUID, attempt_id: UUID) -> Any:
    return payments.view(ctx, reach.child_with_fees(ctx, student_id), attempt_id)


def receipt(ctx: Context, student_id: UUID, receipt_id: UUID) -> Any:
    return fees.receipt(ctx, reach.child_with_fees(ctx, student_id), receipt_id)


def receipt_file(ctx: Context, student_id: UUID, receipt_id: UUID) -> bytes:
    return fees.receipt_as_file(ctx, reach.child_with_fees(ctx, student_id), receipt_id)
