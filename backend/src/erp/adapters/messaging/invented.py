"""A provider that sends nothing, for development and tests only.

A phone number ending in 0000 is refused, and one ending in 9999 gets no answer.
"""

from erp.adapters.messaging.base import Account, Refused

SENT: list[tuple[str, str, str]] = []  # way, phone, text


class Invented:
    def send(self, account: Account, way: str, phone: str, text: str) -> None:
        if account.secret == "wrong" or phone.endswith("0000"):  # noqa: S105
            raise Refused
        if phone.endswith("9999"):
            raise TimeoutError
        SENT.append((way, phone, text))
        del SENT[:-100]
