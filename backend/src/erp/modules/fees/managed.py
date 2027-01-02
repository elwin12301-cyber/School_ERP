"""Fee heads that another feature charges by itself; the class plan leaves them alone."""

from uuid import UUID

from sqlalchemy import select

from erp.core.errors import invalid
from erp.core.request_context import Context
from erp.modules.fees.models import FeeAmount, FeeHead


def use_head(ctx: Context, school_id: UUID, head_id: UUID | None, manager: str) -> None:
    """From now on this head is charged by one feature, and the one it had before is not."""
    heads = list(ctx.db.scalars(select(FeeHead).where(FeeHead.school_id == school_id)))
    chosen = next((h for h in heads if h.id == head_id), None)
    if head_id is not None:
        if chosen is None or chosen.status != "active" or chosen.applies_to != "optional":
            raise invalid("fee_head_id", "unknown")
        in_plan = select(FeeAmount.fee_head_id).where(FeeAmount.fee_head_id == head_id).limit(1)
        if chosen.managed_by not in (None, manager) or ctx.db.scalar(in_plan):
            raise invalid("fee_head_id", "in_use")
    for head in heads:
        if head is chosen:
            head.managed_by = manager
        elif head.managed_by == manager:
            head.managed_by = None
    ctx.db.flush()
