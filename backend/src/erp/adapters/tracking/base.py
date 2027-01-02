from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class Account:
    key_id: str
    secret: str


@dataclass(frozen=True)
class Position:
    latitude: float
    longitude: float
    seen_at: datetime


class Provider(Protocol):
    def position(self, account: Account, device: str) -> Position | None:
        """The last place the device reported, or nothing. May raise when the service fails."""
        ...
