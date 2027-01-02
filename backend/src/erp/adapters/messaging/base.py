"""What a provider of SMS or WhatsApp must do (feature 010, FR-012)."""

from dataclasses import dataclass
from typing import Protocol


class Refused(Exception):
    """The provider certainly did not take the message, so it may be tried again."""


@dataclass(frozen=True)
class Account:
    key_id: str
    secret: str


class Provider(Protocol):
    def send(self, account: Account, way: str, phone: str, text: str) -> None:
        """Returns when the provider has taken the message. Any other failure than `Refused`
        means that nobody knows whether it was taken."""
        ...
