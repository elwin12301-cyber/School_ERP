from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import Query
from pydantic import AwareDatetime

from erp.core import paging
from erp.core.request_context import Ctx, allow, secure_router
from erp.core.schemas import Output
from erp.modules.audit import service
from erp.modules.audit.models import AuditEvent

router = secure_router("Audit")
From = Annotated[AwareDatetime | None, Query(alias="from")]


class AuditEventOut(Output):
    id: UUID
    occurred_at: datetime
    actor_type: Literal["user", "platform", "system", "anonymous"]
    actor_id: UUID | None
    actor_label: str
    action: str
    target_type: str | None
    target_id: UUID | None
    school_id: UUID | None
    campus_id: UUID | None
    result: Literal["success", "denied", "failed"]
    old_values: dict[str, Any] | None
    new_values: dict[str, Any] | None


class AuditPage(Output):
    items: list[AuditEventOut]
    next_cursor: str | None


def describe(rows: list[AuditEvent], following: str | None) -> AuditPage:
    names = [n for n in AuditEventOut.model_fields if n != "actor_id"]
    return AuditPage(
        items=[
            AuditEventOut.model_validate(
                {**{n: getattr(r, n) for n in names}, "actor_id": r.actor_user_id}
            )
            for r in rows
        ],
        next_cursor=following,
    )


@router.get("/audit-events", operation_id="listAuditEvents", openapi_extra=allow("audit.view"))
def list_audit_events(
    ctx: Ctx,
    actor_id: UUID | None = None,
    target_id: UUID | None = None,
    action: str | None = None,
    start: From = None,
    to: AwareDatetime | None = None,
    cursor: paging.Cursor = None,
    limit: paging.Limit = 50,
) -> AuditPage:
    scopes = ctx.grants.scopes("audit.view")
    found = service.search(ctx.db, scopes, actor_id, target_id, action, start, to, cursor, limit)
    return describe(*found)


@router.get(
    "/platform/audit-events",
    operation_id="listPlatformAuditEvents",
    openapi_extra=allow("platform.audit"),
    tags=["Platform"],
)
def list_platform_audit_events(
    ctx: Ctx,
    actor_id: UUID | None = None,
    target_id: UUID | None = None,
    action: str | None = None,
    start: From = None,
    to: AwareDatetime | None = None,
    cursor: paging.Cursor = None,
    limit: paging.Limit = 50,
) -> AuditPage:
    scopes = ctx.grants.scopes("platform.audit")
    found = service.search(ctx.db, scopes, actor_id, target_id, action, start, to, cursor, limit)
    return describe(*found)
