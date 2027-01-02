"""A service that knows no real vehicle, for development and tests only.

A device ending in 0000 has reported nothing, one ending in 9999 gets no answer, and one ending in
7777 reported an hour ago.
"""

from datetime import timedelta

from erp.adapters.tracking.base import Account, Position
from erp.core import clock


class Invented:
    def position(self, account: Account, device: str) -> Position | None:
        if account.secret == "wrong" or device.endswith("9999"):  # noqa: S105
            raise TimeoutError
        if device.endswith("0000"):
            return None
        shift = sum(map(ord, device)) % 100 / 10_000
        seen = clock.now() - timedelta(hours=1 if device.endswith("7777") else 0)
        return Position(13.0 + shift, 80.2 + shift, seen)
