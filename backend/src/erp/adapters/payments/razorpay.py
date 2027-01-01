"""Razorpay (research R6). Formats are those of its public documentation, read on 2027-01-01."""

import base64
import hashlib
import hmac
import json
from collections.abc import Mapping
from datetime import UTC, date, datetime
from threading import BoundedSemaphore
from typing import Any, Literal
from urllib.parse import quote
from zoneinfo import ZoneInfo

import httpx

from erp.adapters.payments.base import (
    Checkout,
    DisputeState,
    Found,
    Keys,
    KeysRefused,
    Line,
    Notice,
    ProviderRefused,
    ProviderUnavailable,
    RefundState,
    Way,
)

API = "https://api.razorpay.com/v1"
CHECKOUT = f"{API}/checkout/embedded"
INDIA = ZoneInfo("Asia/Kolkata")
TIMEOUT = httpx.Timeout(5, connect=3)
PAGE = 1000

# Requests hold a database connection while they wait, so only a few may wait at the same time.
_places = BoundedSemaphore(3)

WAYS: dict[str, Way] = {
    "upi": "upi",
    "card": "card",
    "emi": "card",
    "netbanking": "net_banking",
    "wallet": "wallet",
}


def client(keys: Keys) -> httpx.Client:
    login = base64.b64encode(f"{keys.key_id}:{keys.secret}".encode()).decode()
    return httpx.Client(headers={"Authorization": f"Basic {login}"}, timeout=TIMEOUT)


def _call(keys: Keys, method: str, path: str, **extra: Any) -> dict[str, Any]:
    if not _places.acquire(timeout=3):
        raise ProviderUnavailable("busy")
    try:
        with client(keys) as http:
            answer = http.request(method, f"{API}{path}", **extra)
        if answer.status_code in (401, 403):
            raise KeysRefused("keys")
        # 409: the same request is still being worked on. 429: too many requests.
        if answer.status_code in (408, 409, 429) or answer.status_code >= 500:
            raise ProviderUnavailable(str(answer.status_code))
        if answer.status_code >= 400:
            raise ProviderRefused(str(answer.status_code))
        found = answer.json()
    except (httpx.HTTPError, ValueError) as error:
        raise ProviderUnavailable(type(error).__name__) from None
    finally:
        _places.release()
    if not isinstance(found, dict):
        raise ProviderUnavailable("format")
    return found


def _moment(seconds: Any) -> datetime:
    return datetime.fromtimestamp(int(seconds), UTC)


class Razorpay:
    def kind_of(self, keys: Keys) -> Literal["test", "live"] | None:
        if keys.key_id.startswith("rzp_test_"):
            return "test"
        return "live" if keys.key_id.startswith("rzp_live_") else None

    def check(self, keys: Keys) -> None:
        _call(keys, "GET", "/orders", params={"count": 1})

    def start_order(self, keys: Keys, amount: int, reference: str) -> str:
        body = {
            "amount": amount,
            "currency": "INR",
            "receipt": reference,
            "notes": {"attempt": reference},
            # Not left to the settings of the account, where a school could choose by hand.
            "payment": {
                "capture": "automatic",
                "capture_options": {"automatic_expiry_period": 7200, "refund_speed": "normal"},
            },
        }
        with _reading():
            found = _call(keys, "POST", "/orders", json=body)
            return str(found["id"])

    def payments_of(self, keys: Keys, order_id: str) -> list[Found]:
        with _reading():
            rows = _call(keys, "GET", f"/orders/{quote(order_id, safe='')}/payments")["items"]
            return [self._payment(r) for r in rows]

    def _payment(self, row: dict[str, Any]) -> Found:
        status: Literal["pending", "paid", "failed"] = "pending"
        # Money that was returned later had arrived before.
        if row["status"] in ("captured", "refunded") and row.get("captured", True):
            status = "paid"
        elif row["status"] == "failed":
            status = "failed"
        return Found(
            number=str(row["id"]),
            order_id=str(row["order_id"]),
            amount=int(row["amount"]),
            currency=str(row["currency"]),
            status=status,
            way=WAYS.get(row.get("method") or "", "other"),
            paid_at=_moment(row["created_at"]),
        )

    def checkout(
        self, keys: Keys, order_id: str, amount: int, name: str, back: str, cancelled: str
    ) -> Checkout:
        return Checkout(
            CHECKOUT,
            {
                "key_id": keys.key_id,
                "order_id": order_id,
                "amount": str(amount),
                "currency": "INR",
                "name": name,
                "callback_url": back,
                "cancel_url": cancelled,
            },
        )

    def prove(self, secret: str, body: bytes, headers: Mapping[str, str]) -> Notice | None:
        wanted = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        given = headers.get("x-razorpay-signature", "")
        if not hmac.compare_digest(wanted.encode(), given.encode()):
            return None
        try:
            found = json.loads(body)
            kind = str(found["event"])
            content = found.get("payload") or {}
            about = {k: (v or {}).get("entity") or {} for k, v in content.items()}
        except ValueError, KeyError, TypeError, AttributeError:
            return None
        part = "dispute" if ".dispute." in kind else kind.split(".")[0]
        entity = about.get(part, {})
        order = entity.get("order_id") or about.get("payment", {}).get("order_id")
        # Without a number, the same content counts as the same message.
        event_id = headers.get("x-razorpay-event-id") or hashlib.sha256(body).hexdigest()
        number = entity.get("id")
        return Notice(
            event_id[:200], kind[:100], str(order) if order else None,
            str(number) if number else None,
        )  # fmt: skip

    def refund(self, keys: Keys, payment: str, amount: int, reference: str) -> RefundState:
        body = {"amount": amount, "speed": "normal", "receipt": reference}
        with _reading():
            found = _call(
                keys,
                "POST",
                f"/payments/{quote(payment, safe='')}/refund",
                json=body,
                headers={"X-Refund-Idempotency": reference},
            )
            return self._refund(found)

    def read_refund(self, keys: Keys, number: str) -> RefundState:
        with _reading():
            return self._refund(_call(keys, "GET", f"/refunds/{quote(number, safe='')}"))

    def _refund(self, row: dict[str, Any]) -> RefundState:
        states: dict[str, Literal["sent", "done", "refused"]] = {
            "pending": "sent",
            "processed": "done",
            "failed": "refused",
        }
        return RefundState(str(row["id"]), states[row["status"]], int(row["amount"]))

    def read_dispute(self, keys: Keys, number: str) -> DisputeState:
        with _reading():
            row = _call(keys, "GET", f"/disputes/{quote(number, safe='')}")
            status: Literal["open", "lost", "won"] = "open"
            if row["status"] in ("lost", "won"):
                status = row["status"]
            taken = int(row.get("amount_deducted") or 0)
            # The provider may hold the money back already while the dispute is open.
            if status == "open" and taken:
                status = "lost"
            return DisputeState(
                str(row["id"]), str(row["payment_id"]), taken or int(row["amount"]), status
            )

    def settled(self, keys: Keys, day: date) -> list[Line]:
        result: list[Line] = []
        skip = 0
        while True:
            params = {"year": day.year, "month": day.month, "day": day.day, "count": PAGE}
            with _reading():
                rows = _call(
                    keys, "GET", "/settlements/recon/combined", params={**params, "skip": skip}
                )["items"]
                result += [self._line(r, day) for r in rows if r.get("settlement_id")]
            if len(rows) < PAGE:
                return result
            skip += PAGE

    def _line(self, row: dict[str, Any], day: date) -> Line:
        kind: Literal["payment", "refund", "other"] = "other"
        if row["type"] == "payment":
            kind = "payment"
        elif row["type"] == "refund":
            kind = "refund"
        tax = int(row.get("tax") or 0)
        arrived = int(row.get("credit") or 0) - int(row.get("debit") or 0)
        amount = {"payment": int(row["amount"]), "refund": -int(row["amount"])}.get(kind, arrived)
        notes = row.get("notes")
        reference = row.get("order_receipt") or (
            notes.get("attempt") if isinstance(notes, dict) else None
        )
        on = row.get("settled_at")
        return Line(
            settlement=str(row["settlement_id"]),
            settled_on=_moment(on).astimezone(INDIA).date() if on else day,
            bank_reference=row.get("settlement_utr"),
            kind=kind,
            number=str(row["entity_id"]),
            amount=amount,
            charge=amount - arrived - tax,  # whether or not the provider's fee contains the tax
            tax=tax,
            reference=str(reference) if reference else None,
        )


class _reading:
    """An answer that is not as documented counts as no answer."""

    def __enter__(self) -> None: ...

    def __exit__(self, kind: type[BaseException] | None, *_: object) -> None:
        if kind is not None and issubclass(kind, (KeyError, TypeError, ValueError, IndexError)):
            raise ProviderUnavailable("format") from None
