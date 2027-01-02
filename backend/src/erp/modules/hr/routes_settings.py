"""Settings of staff and human resources. See contracts/openapi.yaml."""

from uuid import UUID

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.hr import schemas as s
from erp.modules.hr import settings

router = secure_router("Staff")
SETTINGS = "/hr/schools/{school_id}/settings"


@router.get(
    SETTINGS,
    operation_id="getStaffSettings",
    openapi_extra=allow("hr.view"),
    response_model=s.Settings,
)
def get_staff_settings(ctx: Ctx, school_id: UUID) -> object:
    """Settings of the school."""
    return settings.view(ctx, school_id)


@router.patch(
    SETTINGS,
    operation_id="saveStaffSettings",
    openapi_extra=allow("hr.setup"),
    response_model=s.Settings,
)
def save_staff_settings(ctx: Ctx, school_id: UUID, body: s.SettingsSave) -> object:
    """Turn the feature on, and its settings."""
    return settings.save(ctx, school_id, body)
