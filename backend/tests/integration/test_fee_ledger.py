"""Thousands of random steps, compared with a second, much simpler calculation (SC-003)."""

import random
from datetime import date, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest

from erp.core.errors import AppError
from erp.modules.fees import ledger

START = date(2026, 6, 1)


@pytest.fixture
def ctx():
    """The ledger adds rows to a session. Here they are only counted."""
    added, user = [], SimpleNamespace(id=uuid4())
    return SimpleNamespace(
        added=added,
        db=SimpleNamespace(add=added.append, flush=lambda: None),
        organization=SimpleNamespace(id=uuid4(), time_zone="Asia/Kolkata"),
        user=user,
        current_user=user,
        label=None,
    )


class Simple:
    """A cash book: what was asked for, less what was given away, less what came in."""

    def __init__(self):
        self.charged = self.conceded = self.received = self.returned = 0

    @property
    def balance(self):
        return self.charged - self.conceded - self.received + self.returned


@pytest.mark.parametrize("seed", range(40))
def test_random_accounts_always_add_up(ctx, seed):
    chance = random.Random(seed)
    account, book = ledger.Account(uuid4(), uuid4(), uuid4()), Simple()
    refused = 0
    for step in range(150):
        action = chance.choice(
            ("charge", "charge", "pay", "pay", "pay", "concede", "reverse", "refund", "advance")
        )
        before = (len(account.entries), dict(account.used), len(ctx.added))
        dues, gone = account.dues, account.reversed_ids
        amount = chance.choice((1, 33, 99, 100, 101, 12_345, 50_000, 250_001))
        try:
            if action == "charge":
                ledger.charge(ctx, account, amount, START + timedelta(days=chance.randrange(300)))
                book.charged += amount
            elif action == "pay":
                row = ledger.add(ctx, account, "payment", -amount, method="cash")
                chosen = None
                if dues and chance.random() < 0.4:
                    due = chance.choice(dues)
                    chosen = [(due.entry.id, min(amount, due.left))] if due.left else None
                ledger.settle(ctx, account, row, chosen)
                book.received += amount
            elif action == "concede" and dues:
                ledger.concede(ctx, account, chance.choice(dues), amount)
                book.conceded += amount
            elif action == "refund":
                ledger.refund(ctx, account, amount, method="cash")
                book.returned += amount
            elif action == "advance" and account.advance:
                ledger.use_advance(ctx, account, min(amount, account.advance), None)
            elif action == "reverse" and account.entries:
                entry = chance.choice(account.entries)
                linked = [
                    e for e in account.entries
                    if e.charge_id == entry.id and e.id not in gone and entry.kind == "charge"
                ]  # fmt: skip
                ledger.reverse(ctx, account, entry)
                for e in (entry, *linked):
                    if e.kind == "charge":
                        book.charged -= e.amount
                    elif e.kind == "payment":
                        book.received += e.amount
                    elif e.kind == "concession":
                        book.conceded += e.amount
        except AppError:
            refused += 1
            # Refusals happen before anything is written, or the request is rolled back.
            del account.entries[before[0] :]
            account.used.clear()
            account.used.update(before[1])
            del ctx.added[before[2] :]
            continue
        account.check()
        assert account.balance == book.balance, (seed, step, action)
        assert account.advance >= 0 and all(d.left >= 0 for d in account.dues)
    assert refused < 150 and account.entries


def test_reversing_a_charge_frees_its_money_and_its_concession(ctx):
    account = ledger.Account(uuid4(), uuid4(), uuid4())
    tuition = ledger.charge(ctx, account, 10_000, START)
    ledger.concede(ctx, account, account.dues[0], 2_500)
    payment = ledger.add(ctx, account, "payment", -7_500, method="cash")
    ledger.settle(ctx, account, payment, None)
    assert account.balance == 0
    ledger.reverse(ctx, account, tuition)
    account.check()
    assert account.balance == -7_500 and account.advance == 7_500 and account.dues == []
    assert len(account.entries) == 5  # nothing was removed


def test_a_concession_on_a_paid_charge_returns_the_difference(ctx):
    account = ledger.Account(uuid4(), uuid4(), uuid4())
    ledger.charge(ctx, account, 10_000, START)
    ledger.settle(ctx, account, ledger.add(ctx, account, "payment", -10_000, method="cash"), None)
    ledger.concede(ctx, account, account.dues[0], 4_000)
    account.check()
    assert account.advance == 4_000
    with pytest.raises(AppError):
        ledger.concede(ctx, account, account.dues[0], 6_001)
    ledger.refund(ctx, account, 4_000, method="cash")
    with pytest.raises(AppError):  # that money has left, so the receipt can no longer be cancelled
        ledger.reverse(ctx, account, account.entries[1])


def test_a_damaged_account_is_stopped(ctx):
    account = ledger.Account(uuid4(), uuid4(), uuid4())
    due = ledger.charge(ctx, account, 100, START)
    account.used[(uuid4(), due.id)] = 50
    with pytest.raises(RuntimeError):
        account.check()
