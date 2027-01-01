"""A school that takes online payments with the invented provider, and a family that pays."""

import secrets
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from erp.adapters.payments import invented
from erp.core.tenancy import tenant_transaction
from erp.modules.payments import jobs, schedule
from tests.fee_api import Fees
from tests.portal_api import Portal

__all__ = ["Paying", "jobs"]


class Paying:
    def __init__(self, org: Any, *names: str) -> None:
        self.org = org
        self.owner = Fees(org, org.person("organization_administrator"))
        self.owner.school(*(names or ("Anu A",)))
        self.cashier = self.owner.as_person(org.person("accountant", 0, name="Cara Cashier"))
        self.head = self.owner.as_person(org.person("principal", 0))
        self.office = Portal(org, self.owner.person)
        self.office.notice()
        self.key = f"inv_test_{secrets.token_hex(6)}"
        self.message_secret = secrets.token_hex(12)

    # The school

    def url(self, rest: str) -> str:
        return f"/schools/{self.owner.school_id}/{rest}"

    def setup(self) -> Any:
        return self.owner.get(self.url("payment-setup"))

    def connect(self, status: int = 200, who: Any = None, **extra: Any) -> Any:
        body = {
            "version": self.setup()["version"], "provider": "invented", "key_id": self.key,
            "key_secret": "secret of the key", "message_secret": self.message_secret, **extra,
        }  # fmt: skip
        return (who or self.owner).call("PUT", self.url("payment-account"), body, status)

    def settings(self, status: int = 200, who: Any = None, **values: Any) -> Any:
        body = {"version": self.setup()["version"], **values}
        return (who or self.owner).call("PATCH", self.url("payment-settings"), body, status)

    def open(self, **values: Any) -> Paying:
        self.connect()
        self.settings(online=True, **values)
        return self

    @property
    def account_id(self) -> UUID:
        return UUID(self.setup()["message_address"].rsplit("/", 1)[1])

    def problems(self, **params: str) -> list[Any]:
        query = "&".join(f"{k}={v}" for k, v in params.items())
        return self.cashier.get(self.url(f"payment-problems?{query}"))["items"]

    def payments(self, query: str = "") -> list[Any]:
        return self.cashier.get(self.url(f"online-payments?{query}"))["items"]

    def read_settlements(self) -> None:
        with tenant_transaction(self.org.id) as db:
            jobs.read_settlements(db, {"account_id": str(self.account_id)})

    # The family

    def parent(self, name: str = "Anu A") -> Any:
        return self.office.family(self.owner.kids[name])

    def start(
        self, family: Any, name: str = "Anu A", count: int = 1, status: int = 201,
        key: str | None = None, **extra: Any,
    ) -> Any:  # fmt: skip
        """Pay the oldest open dues."""
        child = f"/family/children/{self.owner.kids[name]['id']}"
        dues = [d for d in family.get(f"{child}/fees")["dues"] if d["open"]][:count]
        body = {"due_ids": [d["id"] for d in dues], "expected": sum(d["open"] for d in dues)}
        headers = {"Idempotency-Key": key or secrets.token_hex(12)}
        answer = family.browser.post(f"{child}/payments", json={**body, **extra}, headers=headers)
        assert answer.status_code == status, (answer.status_code, answer.text)
        return answer.json()

    def state(self, family: Any, attempt: Any, status: int = 200) -> Any:
        path = f"/family/children/{attempt['student_id']}/payments/{attempt['id']}"
        return family.get(path, status)

    # The provider

    def pay(self, attempt: Any, status: str = "paid", **changed: Any) -> str:
        return invented.pay(self.key, attempt["checkout"]["fields"]["order_id"], status, **changed)

    def send(
        self, kind: str, number: str, order_id: str | None = None, *, secret: str | None = None,
        status: int = 200, message: tuple[bytes, str] | None = None,
    ) -> tuple[bytes, str]:  # fmt: skip
        """A message, sent without a session and from no browser."""
        own = secret or self.message_secret
        body, signature = message or invented.sign(own, kind, number, order_id)
        browser = self.org.browser()
        del browser.headers["Origin"]
        answer = browser.post(
            f"/provider-messages/{self.account_id}", content=body,
            headers={"X-Signature": signature, "Content-Type": "application/json"},
        )  # fmt: skip
        assert answer.status_code == status, answer.text
        return body, signature

    def confirm(self, attempt: Any, number: str, **extra: Any) -> tuple[bytes, str]:
        order = attempt["checkout"]["fields"]["order_id"]
        found = self.send("payment.captured", number, order, **extra)
        self.org.world.work()
        return found

    def paid(self, name: str = "Anu A", count: int = 1, family: Any = None) -> tuple[Any, str]:
        attempt = self.start(family or self.parent(name), name, count)
        number = self.pay(attempt)
        self.confirm(attempt, number)
        return attempt, number

    def line(self, settlement: str, kind: str, number: str, amount: int, **extra: Any) -> None:
        """One line of today's transfer."""
        today = schedule.local_day(datetime.now(UTC), "Asia/Kolkata").isoformat()
        with invented.book(self.key) as data:
            data["lines"].append(
                {
                    "settlement": settlement, "settled_on": today, "bank_reference": "UTR1",
                    "kind": kind, "number": number, "amount": amount, "charge": 0, "tax": 0,
                    "reference": None, **extra,
                }
            )  # fmt: skip
