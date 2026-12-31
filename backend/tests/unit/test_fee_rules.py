"""Money, late fees and amounts in words (FR-010, FR-014, FR-022)."""

from datetime import date, timedelta

import pytest

from erp.modules.fees.rules import LateRule, hundredths, in_words, part, raised, spread


def test_percentages_never_lose_a_paisa():
    assert part(10_000, 5_000) == 5_000
    assert part(101, 5_000) == 51 and part(33, 3_333) == 11
    assert part(125_001, hundredths(33.33)) == 41_663
    for amount in range(1, 300):
        for percent in (1, 1_250, 3_333, 6_667, 10_000):
            assert abs(part(amount, percent) - amount * percent / 10_000) <= 0.5
    assert part(999, 10_000) == 999


def test_raised_amounts_are_rounded_to_a_step():
    assert raised(1_000_000, 10, 1_000) == 1_100_000
    assert raised(123_400, 7.5, 1_000) == 133_000  # 1,326.55 becomes 1,330
    assert raised(100_000, -50, 1_000) == 50_000
    assert raised(100, -50, 1_000) == 1_000


def test_money_goes_to_dues_in_order():
    assert spread(500, [200, 200, 200]) == ([200, 200, 100], 0)
    assert spread(700, [200, 200, 200]) == ([200, 200, 200], 100)
    assert spread(0, [200]) == ([0], 0)


def test_late_fees_start_after_the_days_of_grace():
    due = date(2028, 2, 25)  # a leap year
    once, daily = LateRule(10, "once", 5_000), LateRule(3, "day", 1_000, 2_500)
    assert once.fee(due, due + timedelta(days=10)) == 0
    assert once.fee(due, date(2028, 3, 7)) == once.fee(due, date(2028, 9, 1)) == 5_000
    assert [daily.fee(due, due + timedelta(days=n)) for n in (3, 4, 5, 6)] == [0, 1000, 2000, 2500]


@pytest.mark.parametrize(
    ("paise", "words"),
    [
        (100, "One rupee only"),
        (12_500_050, "One lakh twenty five thousand rupees and fifty paise only"),
        (1_234_567_800, "One crore twenty three lakh forty five thousand six hundred seventy eight"
         " rupees only"),
        (1_900, "Nineteen rupees only"),
        (50, "Zero rupees and fifty paise only"),
    ],
)  # fmt: skip
def test_amounts_in_words(paise, words):
    assert in_words(paise) == words
