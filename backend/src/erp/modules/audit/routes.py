from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import Query
from pydantic import AwareDatetime

from erp.core import paging
from erp.core.request_context import Ctx, allow, secure_router
from erp.core.schemas import Output
from erp.modules.access import public as access
from erp.modules.audit import service
from erp.modules.audit.models import AuditEvent
from erp.modules.audit.public import permission_to_read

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
    hidden_fields: list[str]


class AuditPage(Output):
    items: list[AuditEventOut]
    next_cursor: str | None


def _readable(grants: access.Grants, row: AuditEvent) -> dict[str, Any]:
    """The values this reader may see, and the names of those they may not."""
    if row.school_id and row.campus_id:
        scope = access.campus(row.school_id, row.campus_id)
    else:
        scope = access.school(row.school_id) if row.school_id else access.ORGANIZATION
    hidden: set[str] = set()

    def allowed(values: dict[str, Any] | None) -> dict[str, Any] | None:
        shown = {}
        for name, value in (values or {}).items():
            needed = permission_to_read(row.action, name)
            if needed and not grants.allows(needed, scope):
                hidden.add(name)
            else:
                shown[name] = value
        return shown if values is not None else None

    old, new = allowed(row.old_values), allowed(row.new_values)
    return {"old_values": old, "new_values": new, "hidden_fields": sorted(hidden)}


def describe(grants: access.Grants, rows: list[AuditEvent], following: str | None) -> AuditPage:
    apart = {"actor_id", "old_values", "new_values", "hidden_fields"}
    names = [n for n in AuditEventOut.model_fields if n not in apart]
    return AuditPage(
        items=[
            AuditEventOut.model_validate(
                {
                    **{n: getattr(r, n) for n in names},
                    "actor_id": r.actor_user_id,
                    **_readable(grants, r),
                }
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
    return describe(ctx.grants, *found)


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
    return describe(ctx.grants, *found)
