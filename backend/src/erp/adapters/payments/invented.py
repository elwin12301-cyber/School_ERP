"""A provider that does not exist, for development, tests and demonstrations (research R14).

It keeps its orders in files, because the web and the background programs must both see them. Its
page asks what should happen. `production` neither offers it nor serves its page.
"""

import fcntl
import hashlib
import hmac
import json
import re
import secrets
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, date, datetime
from html import escape
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from erp.adapters.payments.base import (
    Checkout,
    DisputeState,
    Found,
    Keys,
    KeysRefused,
    Line,
    Notice,
    ProviderRefused,
    RefundState,
)
from erp.core import clock
from erp.core.settings import get_settings

ADDRESS = "/api/invented-provider"
NUMBER = re.compile(r"(order|pay|rfnd|disp)_[0-9a-f]{20}")


def _new(kind: str) -> str:
    return f"{kind}_{secrets.token_hex(10)}"


def _path(key_id: str) -> Path:
    name = hashlib.sha256(key_id.encode()).hexdigest()[:32]
    return get_settings().upload_dir / "invented-provider" / f"{name}.json"


@contextmanager
def book(key_id: str) -> Iterator[dict[str, Any]]:
    """Everything that one account of the provider knows. Changes are kept."""
    path = _path(key_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+", encoding="utf-8") as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        file.seek(0)
        old = file.read()
        empty: dict[str, Any] = {"orders": {}, "payments": {}, "refunds": {}, "disputes": {}}
        data = json.loads(old) if old else {**empty, "lines": []}
        yield data
        new = json.dumps(data)
        if new != old:
            file.seek(0)
            file.truncate()
            file.write(new)


def pay(key_id: str, order_id: str, status: str = "paid", **changed: Any) -> str:
    """Somebody pays at the provider."""
    with book(key_id) as data:
        number = _new("pay")
        data["payments"][number] = {
            "order_id": order_id,
            "amount": data["orders"][order_id]["amount"],
            "currency": "INR",
            "status": status,
            "way": "upi",
            "at": clock.now().timestamp(),
            **changed,
        }
        return number


def sign(secret: str, kind: str, number: str, order_id: str | None = None) -> tuple[bytes, str]:
    """A message as the provider sends it, with its signature."""
    content = {"id": _new("evt"), "kind": kind, "number": number, "order_id": order_id}
    body = json.dumps(content).encode()
    return body, hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


class Invented:
    def kind_of(self, keys: Keys) -> Literal["test", "live"] | None:
        return "test" if keys.key_id.startswith("inv_test_") else None

    def check(self, keys: Keys) -> None:
        if keys.secret == "wrong":  # noqa: S105  the one value that it refuses
            raise KeysRefused("keys")

    def start_order(self, keys: Keys, amount: int, reference: str) -> str:
        self.check(keys)
        number = _new("order")
        with book(keys.key_id) as data:
            data["orders"][number] = {"amount": amount, "reference": reference}
        return number

    def payments_of(self, keys: Keys, order_id: str) -> list[Found]:
        with book(keys.key_id) as data:
            return [
                Found(
                    number, order_id, p["amount"], p["currency"], p["status"], p["way"],
                    datetime.fromtimestamp(p["at"], UTC),
                )
                for number, p in data["payments"].items()
                if p["order_id"] == order_id
            ]  # fmt: skip

    def checkout(
        self, keys: Keys, order_id: str, amount: int, name: str, back: str, cancelled: str
    ) -> Checkout:
        fields = {
            "key_id": keys.key_id,
            "order_id": order_id,
            "amount": str(amount),
            "name": name,
            "callback_url": back,
            "cancel_url": cancelled,
        }
        return Checkout(ADDRESS, fields)

    def prove(self, secret: str, body: bytes, headers: Mapping[str, str]) -> Notice | None:
        wanted = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(wanted.encode(), headers.get("x-signature", "").encode()):
            return None
        found = json.loads(body)
        return Notice(found["id"], found["kind"], found["order_id"], found["number"])

    def refund(self, keys: Keys, payment: str, amount: int, reference: str) -> RefundState:
        with book(keys.key_id) as data:
            for number, r in data["refunds"].items():
                if r["reference"] == reference:
                    return RefundState(number, r["status"], r["amount"])
            paid = data["payments"].get(payment)
            kept = [r for r in data["refunds"].values() if r["payment"] == payment]
            gone = sum(r["amount"] for r in kept if r["status"] != "refused")
            if paid is None or amount + gone > paid["amount"]:
                raise ProviderRefused("amount")
            number = _new("rfnd")
            entry = {"payment": payment, "amount": amount, "reference": reference}
            data["refunds"][number] = {**entry, "status": "sent"}
            return RefundState(number, "sent", amount)

    def read_refund(self, keys: Keys, number: str) -> RefundState:
        with book(keys.key_id) as data:
            r = data["refunds"].get(number)
        if r is None:
            raise ProviderRefused("unknown")
        return RefundState(number, r["status"], r["amount"])

    def read_dispute(self, keys: Keys, number: str) -> DisputeState:
        with book(keys.key_id) as data:
            d = data["disputes"].get(number)
        if d is None:
            raise ProviderRefused("unknown")
        return DisputeState(number, d["payment"], d["amount"], d["status"])

    def settled(self, keys: Keys, day: date) -> list[Line]:
        with book(keys.key_id) as data:
            rows = [r for r in data["lines"] if r["settled_on"] == day.isoformat()]
        return [Line(**{**r, "settled_on": day}) for r in rows]


# The page

page = APIRouter(include_in_schema=False)

HTML = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width"><title>Invented payment provider</title>
<style>body{{font:1.1rem/1.5 system-ui;max-width:28rem;margin:2rem auto;padding:0 1rem}}
button{{display:block;width:100%;min-height:3rem;margin:.75rem 0;font:inherit}}</style></head><body>
<main><h1>Invented payment provider</h1>
<p>This is a test. No money moves. {name} asks for ₹{rupees}.</p>
<form method="post" action="{address}/answer">{fields}
<button name="answer" value="paid">Pay</button>
<button name="answer" value="failed">Let the payment fail</button>
<button name="answer" value="pending">Give no answer yet</button>
<button name="answer" value="cancelled">Cancel</button></form></main></body></html>"""


def _headers() -> dict[str, str]:
    rule = "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'"
    return {"Content-Security-Policy": rule, "Cache-Control": "no-store"}


def _known(data: dict[str, Any], order_id: str) -> bool:
    return bool(NUMBER.fullmatch(order_id)) and order_id in data["orders"]


@page.post(ADDRESS)
async def show(request: Request) -> Response:
    form = {k: str(v) for k, v in (await request.form()).items()}
    with book(form.get("key_id", "")) as data:
        if not _known(data, form.get("order_id", "")):
            return HTMLResponse("Unknown order", 404)
        amount = data["orders"][form["order_id"]]["amount"]
    kept = ("key_id", "order_id", "callback_url", "cancel_url")
    fields = "".join(
        f'<input type="hidden" name="{k}" value="{escape(form.get(k, ""))}">' for k in kept
    )
    shown = HTML.format(
        name=escape(form.get("name", "")), rupees=f"{amount / 100:,.2f}", address=ADDRESS,
        fields=fields,
    )  # fmt: skip
    return HTMLResponse(shown, headers=_headers())


@page.post(f"{ADDRESS}/answer")
async def answer(request: Request) -> Response:
    form = {k: str(v) for k, v in (await request.form()).items()}
    chosen = form.get("answer", "")
    with book(form.get("key_id", "")) as data:
        if not _known(data, form.get("order_id", "")):
            return HTMLResponse("Unknown order", 404)
    target = form.get("cancel_url" if chosen == "cancelled" else "callback_url", "")
    own = f"{get_settings().public_scheme}://{request.headers.get('host', '')}/"
    if not target.startswith(own):  # never leads to another site
        return HTMLResponse("Unknown address", 400)
    if chosen in ("paid", "failed", "pending"):
        pay(form["key_id"], form["order_id"], chosen)
    # 307 sends a form again, as a provider does. 303 opens an address.
    return RedirectResponse(target, 303 if chosen == "cancelled" else 307)
