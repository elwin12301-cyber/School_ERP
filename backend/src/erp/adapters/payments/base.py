"""What the system needs from a payment provider (research R6). Amounts are whole paise.

Nothing outside this package knows how a provider works. Details of the payer, such as a UPI
address, a card or an email, are never taken from an answer.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal, Protocol

Way = Literal["upi", "card", "net_banking", "wallet", "other"]


class ProviderRefused(Exception):
    """A final answer: no. The text is a short code and never holds a secret."""


class KeysRefused(ProviderRefused):
    """The provider does not know these keys."""


class ProviderUnavailable(Exception):
    """No answer, or none that can be relied on. Asking again later is safe."""


@dataclass(frozen=True)
class Keys:
    key_id: str
    secret: str

    def __repr__(self) -> str:
        return "Keys(hidden)"


@dataclass(frozen=True)
class Checkout:
    """A form that the browser sends to the provider's own page."""

    address: str
    fields: dict[str, str]


@dataclass(frozen=True)
class Found:
    """A payment as the provider knows it."""

    number: str
    order_id: str
    amount: int
    currency: str
    status: Literal["pending", "paid", "failed"]
    way: Way
    paid_at: datetime


@dataclass(frozen=True)
class Notice:
    """The numbers in a genuine message. Its content is never believed (research R7)."""

    event_id: str
    kind: str
    order_id: str | None
    number: str | None  # of the payment, refund or dispute


@dataclass(frozen=True)
class RefundState:
    number: str
    status: Literal["sent", "done", "refused"]
    amount: int


@dataclass(frozen=True)
class DisputeState:
    number: str
    payment: str
    amount: int
    status: Literal["open", "lost", "won"]


@dataclass(frozen=True)
class Line:
    """One line of a transfer to the school's bank."""

    settlement: str
    settled_on: date
    bank_reference: str | None
    kind: Literal["payment", "refund", "other"]
    number: str
    amount: int  # before the provider's charge. Negative if it was taken from the school
    charge: int
    tax: int
    reference: str | None  # our own number, given with the order


class Provider(Protocol):
    def kind_of(self, keys: Keys) -> Literal["test", "live"] | None:
        """Whether the keys are for tests. None if they do not look like keys of this provider."""

    def check(self, keys: Keys) -> None:
        """Fails unless the provider accepts the keys."""

    def start_order(self, keys: Keys, amount: int, reference: str) -> str:
        """The provider's number of a new order."""

    def payments_of(self, keys: Keys, order_id: str) -> list[Found]:
        """Every try to pay an order."""

    def checkout(
        self, keys: Keys, order_id: str, amount: int, name: str, back: str, cancelled: str
    ) -> Checkout:
        """Where the guardian pays. Calls nobody."""

    def prove(self, secret: str, body: bytes, headers: Mapping[str, str]) -> Notice | None:
        """The notice, or None if the message is not genuine."""

    def refund(self, keys: Keys, payment: str, amount: int, reference: str) -> RefundState:
        """Return money. Safe to repeat with the same reference."""

    def read_refund(self, keys: Keys, number: str) -> RefundState: ...

    def read_dispute(self, keys: Keys, number: str) -> DisputeState: ...

    def settled(self, keys: Keys, day: date) -> list[Line]:
        """Every line of the transfers of a day."""
