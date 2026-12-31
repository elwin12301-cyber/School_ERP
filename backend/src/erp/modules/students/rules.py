"""Rules about names, numbers and dates of students. No database access."""

import re
import unicodedata
from collections.abc import Iterable, Mapping
from datetime import date
from uuid import UUID

from erp.core.errors import invalid

MAX_AGE_YEARS = 100
IDENTITY = ("full_name", "born_on", "gender")


def search_form(text: str) -> str:
    """The form in which names are stored for searching, in any script (research R9)."""
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def number_key(number: str) -> str:
    """Numbers that differ only in capitals or spaces are the same number."""
    return "".join(unicodedata.normalize("NFKC", number).casefold().split())


def like(text: str) -> str:
    """A pattern that finds the text anywhere."""
    escaped = text.replace("\\", r"\\").replace("%", r"\%").replace("_", r"\_")
    return f"%{escaped}%"


def digits(text: str) -> str:
    """Digits of any script, as 0 to 9."""
    return "".join(str(unicodedata.digit(c)) for c in text if c.isdigit())


def phone(text: str) -> str | None:
    """A phone number in international form. None if it cannot be one."""
    cleaned = re.sub(r"[\s().-]", "", text)
    international = cleaned.startswith(("+", "00"))
    if not re.fullmatch(r"\+?\d+", cleaned):
        return None
    found = digits(cleaned)
    if international:
        found = found.removeprefix("00") if cleaned.startswith("00") else found
        return f"+{found}" if 8 <= len(found) <= 15 else None
    if len(found) == 12 and found.startswith("91"):
        found = found[2:]
    found = found.removeprefix("0")
    return f"+91{found}" if len(found) == 10 else None


def format_number(prefix: str, width: int, number: int, joined_on: date) -> str:
    return prefix.replace("{year}", str(joined_on.year)) + str(number).zfill(width)


def check_prefix(prefix: str) -> None:
    if set("{}") & set(prefix.replace("{year}", "")):
        raise invalid("number_prefix", "invalid")


def check_birth(born_on: date, today: date) -> None:
    if born_on >= today:
        raise invalid("born_on", "in_future")
    if today.year - born_on.year > MAX_AGE_YEARS:
        raise invalid("born_on", "too_early")


def status(joined_on: date, last_day: date | None, today: date) -> str:
    if joined_on > today:
        return "upcoming"
    return "former" if last_day is not None and last_day < today else "present"


def natural(text: str) -> list[tuple[int, int, str]]:
    """Sorts A-9 before A-10."""
    return [
        (0, int(part), "") if part.isdigit() else (1, 0, part)
        for part in re.split(r"(\d+)", text)
        if part
    ]


def next_numbers(count: int, reserved: Iterable[int]) -> list[int]:
    """The first free roll numbers. Numbers of students who left the section stay theirs."""
    taken, number = set(reserved), 1
    found: list[int] = []
    while len(found) < count:
        if number not in taken:
            found.append(number)
        number += 1
    return found


def share_out(students: Iterable[UUID], houses: Mapping[UUID, int]) -> dict[UUID, UUID]:
    """Give each student the house that has the fewest, starting from the present counts."""
    counts, result = dict(houses), {}
    for student in students:
        smallest = min(counts, key=lambda h: counts[h])
        counts[smallest] += 1
        result[student] = smallest
    return result
