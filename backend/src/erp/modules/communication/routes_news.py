"""What a signed-in person is told, and what they wish to receive. See contracts/openapi.yaml."""

from uuid import UUID

from fastapi import Response

from erp.core.paging import Cursor
from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.communication import news
from erp.modules.communication import schemas as s
from erp.modules.students.public import download

staff_router = secure_router("My notices")
family_router = secure_router("Family")


@staff_router.get(
    "/me/circulars",
    operation_id="listMyCirculars",
    openapi_extra=allow("session"),
    response_model=s.NewsPage,
)
def list_my_circulars(ctx: Ctx, cursor: Cursor = None) -> object:
    """News for me."""
    return news.mine(ctx, cursor)


@staff_router.post(
    "/me/circulars/{circular_id}/seen",
    operation_id="seeMyCircular",
    openapi_extra=allow("session"),
    response_model=s.News,
)
def see_my_circular(ctx: Ctx, circular_id: UUID) -> object:
    """Mark as seen."""
    return news.see_mine(ctx, circular_id)


@staff_router.post(
    "/me/circulars/{circular_id}/answer",
    operation_id="answerMyCircular",
    openapi_extra=allow("session"),
    response_model=s.News,
)
def answer_my_circular(ctx: Ctx, circular_id: UUID, body: s.Answer) -> object:
    """Answer yes or no."""
    return news.answer_mine(ctx, circular_id, body.answer)


@staff_router.get(
    "/me/circulars/{circular_id}/file",
    operation_id="downloadMyCircularFile",
    openapi_extra=allow("session"),
    response_class=Response,
    responses={200: {"content": {"application/octet-stream": {}}}},
)
def download_my_circular_file(ctx: Ctx, circular_id: UUID) -> Response:
    """The file."""
    return download(*news.my_file(ctx, circular_id))


@staff_router.get(
    "/me/preferences",
    operation_id="getMyPreferences",
    openapi_extra=allow("session"),
    response_model=s.Preferences,
)
def get_my_preferences(ctx: Ctx) -> object:
    """What I receive."""
    return news.my_preferences(ctx)


@staff_router.put(
    "/me/preferences",
    operation_id="saveMyPreferences",
    openapi_extra=allow("session"),
    response_model=s.Preferences,
)
def save_my_preferences(ctx: Ctx, body: s.Preference) -> object:
    """Change it."""
    return news.save_mine(ctx, body.way, body.allowed)


@family_router.get(
    "/family/circulars",
    operation_id="listFamilyCirculars",
    openapi_extra=allow("guardian"),
    response_model=s.NewsPage,
)
def list_family_circulars(ctx: Ctx, cursor: Cursor = None) -> object:
    """News for me."""
    return news.family(ctx, cursor)


@family_router.post(
    "/family/circulars/{circular_id}/seen",
    operation_id="seeFamilyCircular",
    openapi_extra=allow("guardian"),
    response_model=s.News,
)
def see_family_circular(ctx: Ctx, circular_id: UUID) -> object:
    """Mark as seen."""
    return news.see_family(ctx, circular_id)


@family_router.post(
    "/family/circulars/{circular_id}/answer",
    operation_id="answerFamilyCircular",
    openapi_extra=allow("guardian"),
    response_model=s.News,
)
def answer_family_circular(ctx: Ctx, circular_id: UUID, body: s.Answer) -> object:
    """Answer yes or no."""
    return news.answer_family(ctx, circular_id, body.answer)


@family_router.get(
    "/family/circulars/{circular_id}/file",
    operation_id="downloadFamilyCircularFile",
    openapi_extra=allow("guardian"),
    response_class=Response,
    responses={200: {"content": {"application/octet-stream": {}}}},
)
def download_family_circular_file(ctx: Ctx, circular_id: UUID) -> Response:
    """The file."""
    return download(*news.family_file(ctx, circular_id))


@family_router.get(
    "/family/preferences",
    operation_id="getFamilyPreferences",
    openapi_extra=allow("guardian"),
    response_model=s.Preferences,
)
def get_family_preferences(ctx: Ctx) -> object:
    """What I receive."""
    return news.family_preferences(ctx)


@family_router.put(
    "/family/preferences",
    operation_id="saveFamilyPreferences",
    openapi_extra=allow("guardian"),
    response_model=s.Preferences,
)
def save_family_preferences(ctx: Ctx, body: s.Preference) -> object:
    """Change it."""
    return news.save_family(ctx, body.way, body.allowed)
