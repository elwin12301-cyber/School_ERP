"""Dues and receipts as a guardian sees them (Story 3, FR-011, FR-012)."""

from typing import Any
from uuid import UUID

from erp.core.request_context import Context
from erp.modules.fees import public as fees
from erp.modules.portal import reach


def view(ctx: Context, student_id: UUID) -> Any:
    child = reach.child_with_fees(ctx, student_id)
    found = fees.account_of(ctx, child)
    return {
        **found,
        "dues": [{**d, "being_checked": False} for d in found["dues"]],
        "refunds": [],
        "online": False,
        "lowest_amount": None,
    }


def receipt(ctx: Context, student_id: UUID, receipt_id: UUID) -> Any:
    return fees.receipt(ctx, reach.child_with_fees(ctx, student_id), receipt_id)


def receipt_file(ctx: Context, student_id: UUID, receipt_id: UUID) -> bytes:
    return fees.receipt_as_file(ctx, reach.child_with_fees(ctx, student_id), receipt_id)
