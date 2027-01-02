"""Settings of communication. See contracts/openapi.yaml."""

from uuid import UUID

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.communication import automatic, setup
from erp.modules.communication import schemas as s

router = secure_router("Communication")
BASE = "/comm/schools/{school_id}"


@router.get(
    BASE + "/settings",
    operation_id="getMessagingSettings",
    openapi_extra=allow("message.setup"),
    response_model=s.MessagingSettings,
)
def get_messaging_settings(ctx: Ctx, school_id: UUID) -> object:
    """Settings."""
    return setup.get(ctx, school_id)


@router.patch(
    BASE + "/settings",
    operation_id="saveMessagingSettings",
    openapi_extra=allow("message.setup"),
    response_model=s.MessagingSettings,
)
def save_messaging_settings(ctx: Ctx, school_id: UUID, body: s.MessagingSave) -> object:
    """Turn on, email, quiet hours."""
    return setup.save(ctx, school_id, body)


@router.get(
    BASE + "/ways",
    operation_id="listMessagingWays",
    openapi_extra=allow("message.setup"),
    response_model=s.Ways,
)
def list_messaging_ways(ctx: Ctx, school_id: UUID) -> object:
    """Phone ways."""
    return setup.ways(ctx, school_id)


@router.put(
    BASE + "/ways/{way}",
    operation_id="saveMessagingWay",
    openapi_extra=allow("message.setup"),
    response_model=s.PhoneAccount,
)
def save_messaging_way(ctx: Ctx, school_id: UUID, way: str, body: s.WaySave) -> object:
    """Provider account."""
    return setup.save_way(ctx, school_id, way, body)


@router.post(
    BASE + "/ways/{way}/test",
    operation_id="testMessagingWay",
    openapi_extra=allow("message.setup"),
    response_model=s.PhoneAccount,
)
def test_messaging_way(ctx: Ctx, school_id: UUID, way: str, body: s.WayTest) -> object:
    """Send a test message."""
    return setup.test_way(ctx, school_id, way, body.phone)


@router.get(
    BASE + "/rules",
    operation_id="listNoticeRules",
    openapi_extra=allow("message.setup"),
    response_model=s.Rules,
)
def list_notice_rules(ctx: Ctx, school_id: UUID) -> object:
    """Automatic notices."""
    return automatic.rules(ctx, school_id)


@router.put(
    BASE + "/rules/{event}",
    operation_id="saveNoticeRule",
    openapi_extra=allow("message.setup"),
    response_model=s.Rule,
)
def save_notice_rule(ctx: Ctx, school_id: UUID, event: str, body: s.RuleSave) -> object:
    """One automatic notice."""
    return automatic.save_rule(ctx, school_id, event, body)


@router.put(
    "/comm/guardians/{guardian_id}/preferences",
    operation_id="saveGuardianPreferences",
    openapi_extra=allow("message.setup"),
    response_model=s.Preferences,
)
def save_guardian_preferences(ctx: Ctx, guardian_id: UUID, body: s.Preference) -> object:
    """For a guardian who asks the office."""
    return setup.guardian_preference(ctx, guardian_id, body.way, body.allowed)
