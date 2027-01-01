"""Two addresses for the payment provider, without a session (research R12)."""

from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request, Response

from erp.core.request_context import Ctx, allow, secure_router
from erp.modules.payments import messages

router = secure_router("Payments")


async def _body(request: Request) -> bytes:
    return await request.body()


@router.post(
    "/provider-messages/{account_id}",
    operation_id="receiveProviderMessage",
    openapi_extra=allow("provider"),
    response_class=Response,
)
def receive_provider_message(
    ctx: Ctx, account_id: UUID, request: Request, body: Annotated[bytes, Depends(_body)]
) -> Response:
    """A signed message. The body is the provider's own."""
    return messages.receive(ctx, account_id, request, body)


@router.post(
    "/payment-returns/{attempt_id}",
    operation_id="returnFromProvider",
    openapi_extra=allow("provider"),
    status_code=303,
    response_class=Response,
)
def return_from_provider(ctx: Ctx, attempt_id: UUID) -> Response:
    """The guardian comes back. Starts a check and leads to the payment page."""
    return messages.came_back(ctx, attempt_id)
