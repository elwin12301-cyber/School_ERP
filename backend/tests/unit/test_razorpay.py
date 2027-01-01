"""Razorpay's formats, from the examples of its public documentation (research R6, R7)."""

import hashlib
import hmac
import json
from datetime import date

import httpx
import pytest

from erp.adapters import payments
from erp.adapters.payments import invented, razorpay
from erp.adapters.payments.base import (
    Keys,
    KeysRefused,
    ProviderRefused,
    ProviderUnavailable,
)
from erp.core.settings import get_settings

KEYS = Keys("rzp_test_1DP5mmOlF5G5ag", "thiskeyissecret")
PAYMENT = {
    "id": "pay_DovGQXOXFDXzXs", "entity": "payment", "amount": 50000, "currency": "INR",
    "status": "captured", "order_id": "order_DovFx48wjYEr2I", "method": "netbanking",
    "amount_refunded": 0, "refund_status": None, "captured": True, "card_id": None,
    "bank": "HDFC", "vpa": "private@upi", "email": "private@example.com",
    "contact": "+919000090000", "fee": 1062, "tax": 162, "created_at": 1577080610,
}  # fmt: skip


@pytest.fixture
def provider(monkeypatch):
    """Answers requests without a network, and remembers them."""

    class Answers:
        status, content, asked = 200, {}, []

        def __call__(self, request):
            self.asked.append(request)
            content = self.content(request) if callable(self.content) else self.content
            return httpx.Response(self.status, json=content)

    answers = Answers()
    answers.asked = []
    real = razorpay.httpx.Client

    def client(**options):
        return real(transport=httpx.MockTransport(answers), **options)

    monkeypatch.setattr(razorpay.httpx, "Client", client)
    return answers


def test_an_order_is_captured_by_itself(provider):
    provider.content = {"id": "order_IluGWxBm9U8zJ8", "status": "created"}
    assert razorpay.Razorpay().start_order(KEYS, 50_000, "a" * 32) == "order_IluGWxBm9U8zJ8"
    (request,) = provider.asked
    body = json.loads(request.content)
    assert str(request.url) == "https://api.razorpay.com/v1/orders"
    assert (body["amount"], body["currency"], body["receipt"]) == (50_000, "INR", "a" * 32)
    assert body["payment"]["capture"] == "automatic" and body["notes"] == {"attempt": "a" * 32}
    assert request.headers["authorization"].startswith("Basic ")


@pytest.mark.parametrize(
    ("status", "captured", "wanted"),
    [
        ("captured", True, "paid"), ("refunded", True, "paid"), ("authorized", False, "pending"),
        ("created", False, "pending"), ("failed", False, "failed"),
    ],
)  # fmt: skip
def test_only_captured_money_counts(provider, status, captured, wanted):
    provider.content = {"items": [{**PAYMENT, "status": status, "captured": captured}]}
    (found,) = razorpay.Razorpay().payments_of(KEYS, "order_DovFx48wjYEr2I")
    assert (found.status, found.amount, found.way) == (wanted, 50_000, "net_banking")
    assert found.order_id == "order_DovFx48wjYEr2I" and found.paid_at.year == 2019
    assert "private" not in str(found) and "9000090000" not in str(found)


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (401, KeysRefused), (400, ProviderRefused), (409, ProviderUnavailable),
        (429, ProviderUnavailable), (500, ProviderUnavailable), (502, ProviderUnavailable),
    ],
)  # fmt: skip
def test_errors(provider, status, error):
    provider.status, provider.content = status, {"error": {"code": "BAD_REQUEST_ERROR"}}
    with pytest.raises(error) as raised:
        razorpay.Razorpay().refund(KEYS, "pay_1", 100, "b" * 32)
    assert type(raised.value) is error and "secret" not in str(raised.value)


def test_an_unexpected_answer_is_no_answer(provider):
    provider.content = {"items": [{"id": "pay_1"}]}
    with pytest.raises(ProviderUnavailable):
        razorpay.Razorpay().payments_of(KEYS, "order_1")
    provider.content = []
    with pytest.raises(ProviderUnavailable):
        razorpay.Razorpay().check(KEYS)


def test_messages_must_be_signed():
    body = json.dumps(
        {
            "event": "payment.captured", "account_id": "acc_1", "contains": ["payment"],
            "payload": {"payment": {"entity": PAYMENT}}, "created_at": 1577080611,
        }
    ).encode()  # fmt: skip
    signature = hmac.new(b"message secret", body, hashlib.sha256).hexdigest()
    headers = httpx.Headers({"X-Razorpay-Signature": signature, "X-Razorpay-Event-Id": "evt_1"})
    prove = razorpay.Razorpay().prove
    notice = prove("message secret", body, headers)
    assert notice.event_id == "evt_1" and notice.kind == "payment.captured"
    assert notice.order_id == PAYMENT["order_id"] and notice.number == PAYMENT["id"]
    assert prove("other secret", body, headers) is None
    assert prove("message secret", body + b" ", headers) is None
    assert prove("message secret", body, httpx.Headers({})) is None
    assert prove("message secret", body, {"x-razorpay-signature": "é"}) is None


def test_numbers_of_disputes_and_refunds():
    def notice(event, **entities):
        payload = {k: {"entity": v} for k, v in entities.items()}
        body = json.dumps({"event": event, "payload": payload}).encode()
        signature = hmac.new(b"s", body, hashlib.sha256).hexdigest()
        return razorpay.Razorpay().prove("s", body, {"x-razorpay-signature": signature})

    found = notice("payment.dispute.lost", payment=PAYMENT, dispute={"id": "disp_1"})
    assert (found.kind, found.number) == ("payment.dispute.lost", "disp_1")
    found = notice("refund.processed", payment=PAYMENT, refund={"id": "rfnd_1"})
    assert found.number == "rfnd_1" and len(found.event_id) == 64


def test_a_refund_can_be_sent_twice(provider):
    provider.content = {
        "id": "rfnd_FP8QHiV938haTz", "entity": "refund", "amount": 500100, "currency": "INR",
        "payment_id": "pay_29QQoUBi66xm2f", "status": "pending", "created_at": 1597078866,
    }  # fmt: skip
    for _ in range(2):
        state = razorpay.Razorpay().refund(KEYS, "pay_29QQoUBi66xm2f", 500_100, "c" * 32)
        assert (state.number, state.status, state.amount) == ("rfnd_FP8QHiV938haTz", "sent", 500100)
    first, second = provider.asked
    assert first.headers["x-refund-idempotency"] == "c" * 32
    assert first.content == second.content and first.url.path.endswith("/pay_29QQoUBi66xm2f/refund")


def test_disputes(provider):
    row = {"id": "disp_1", "payment_id": "pay_1", "amount": 10000, "amount_deducted": 0}
    for status, taken, wanted in (
        ("open", 0, "open"), ("under_review", 10000, "lost"), ("lost", 10000, "lost"),
        ("won", 0, "won"), ("closed", 0, "open"),
    ):  # fmt: skip
        provider.content = {**row, "status": status, "amount_deducted": taken}
        found = razorpay.Razorpay().read_dispute(KEYS, "disp_1")
        assert (found.status, found.amount) == (wanted, 10_000), status


def test_settlement_lines(provider):
    common = {
        "currency": "INR", "settled": True, "settled_at": 1568176198,
        "settlement_id": "setl_DHJTJLiS", "settlement_utr": "1568176198HEMBFWQL",
    }  # fmt: skip
    items = [
        {**common, "entity_id": "pay_1", "type": "payment", "debit": 0, "credit": 97_100,
         "amount": 100_000, "fee": 2_900, "tax": 442, "order_receipt": "d" * 32, "notes": "[]"},
        {**common, "entity_id": "rfnd_1", "type": "refund", "debit": 50_000, "credit": 0,
         "amount": 50_000, "fee": 0, "tax": 0, "notes": None},
        {**common, "entity_id": "adj_1", "type": "adjustment", "debit": 1_012, "credit": 0,
         "amount": 1_012, "fee": 0, "tax": 0, "settlement_utr": None},
        {**common, "entity_id": "pay_2", "type": "payment", "debit": 0, "credit": 1,
         "amount": 1, "settlement_id": None},
    ]  # fmt: skip
    provider.content = {"entity": "collection", "count": 4, "items": items}
    paid, back, other = razorpay.Razorpay().settled(KEYS, date(2019, 9, 11))
    assert (paid.amount, paid.charge, paid.tax) == (100_000, 2_458, 442)
    assert paid.reference == "d" * 32 and paid.settled_on == date(2019, 9, 11)
    assert (back.kind, back.amount, back.charge) == ("refund", -50_000, 0)
    assert (other.kind, other.amount, other.bank_reference) == ("other", -1_012, None)
    total = sum(x.amount - x.charge - x.tax for x in (paid, back, other))
    assert total == 97_100 - 50_000 - 1_012


def test_real_and_test_keys_never_mix(monkeypatch):
    real, test = Keys("rzp_live_1", "s"), Keys("rzp_test_1", "s")
    own = Keys("inv_test_1", "s")
    assert payments.fits("razorpay", test) and not payments.fits("razorpay", real)
    assert payments.fits("invented", own) and not payments.fits("razorpay", own)
    monkeypatch.setattr(get_settings(), "environment", "production")
    assert payments.fits("razorpay", real) and not payments.fits("razorpay", test)
    assert not payments.fits("invented", own) and payments.offered() == ["razorpay"]
    with pytest.raises(ValueError, match="does not use"):
        payments.by_name("invented")


def test_keys_are_not_shown_by_accident():
    assert "secret" not in repr(KEYS) and "rzp" not in f"{KEYS}"


def test_the_form_contains_no_secret():
    form = razorpay.Razorpay().checkout(KEYS, "order_1", 100, "A School", "http://a/", "http://b/")
    assert form.address == "https://api.razorpay.com/v1/checkout/embedded"
    assert set(form.fields) == {
        "key_id", "order_id", "amount", "currency", "name", "callback_url", "cancel_url",
    }  # fmt: skip
    assert KEYS.secret not in str(form)
    assert KEYS.secret not in str(invented.Invented().checkout(KEYS, "o", 1, "n", "b", "c"))
