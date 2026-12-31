"""Rules about money. No database access. Amounts are whole numbers of paise."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date


def part(amount: int, hundredths: int) -> int:
    """A percentage of an amount, given in hundredths of a percent. Halves are rounded up."""
    return (amount * hundredths * 2 + 10_000) // 20_000


def hundredths(percent: float) -> int:
    return round(percent * 100)


def raised(amount: int, percent: float, step: int) -> int:
    """An amount changed by a percentage and rounded to the nearest step."""
    exact = amount * (10_000 + hundredths(percent))
    return max((exact * 2 + step * 10_000) // (step * 20_000) * step, step)


@dataclass(frozen=True)
class LateRule:
    grace: int
    per: str  # once or day
    amount: int
    maximum: int | None = None

    def fee(self, due_on: date, today: date) -> int:
        """Nothing until the days of grace are over. A daily fee counts from the first day after."""
        late = (today - due_on).days - self.grace
        if late <= 0:
            return 0
        fee = self.amount * late if self.per == "day" else self.amount
        return min(fee, self.maximum) if self.maximum else fee


def spread(amount: int, lefts: Sequence[int]) -> tuple[list[int], int]:
    """Use money for dues in their order. Returns the parts, and what is left of the money."""
    parts = []
    for left in lefts:
        used = min(amount, left)
        parts.append(used)
        amount -= used
    return parts, amount


ONES = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen"
    " sixteen seventeen eighteen nineteen"
).split()
TENS = "x x twenty thirty forty fifty sixty seventy eighty ninety".split()


def _words(number: int) -> Iterable[str]:
    for size, name in ((10_000_000, "crore"), (100_000, "lakh"), (1_000, "thousand")):
        if number >= size:
            yield from _words(number // size)
            yield name
            number %= size
    if number >= 100:
        yield from (ONES[number // 100], "hundred")
        number %= 100
    if number >= 20:
        yield TENS[number // 10]
        number %= 10
    if number:
        yield ONES[number]


def in_words(paise: int) -> str:
    """As written on Indian receipts: one lakh twenty thousand rupees and fifty paise only."""
    rupees, rest = divmod(paise, 100)
    text = " ".join(_words(rupees)) or "zero"
    text += " rupee" if rupees == 1 else " rupees"
    if rest:
        text += f" and {' '.join(_words(rest))} paise"
    return f"{text[0].upper()}{text[1:]} only"
