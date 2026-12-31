"""Names, numbers and dates of students (FR-001, FR-002, FR-008, FR-014, FR-020)."""

from datetime import date
from uuid import uuid4

import pytest

from erp.core.errors import AppError
from erp.modules.students import rules


def test_search_form_joins_ways_of_writing_the_same_name():
    assert rules.search_form("  KAVYA   Kumar ") == "kavya kumar"
    assert rules.search_form("ＡＢＣ") == "abc"
    assert rules.search_form("கவிதா") in rules.search_form("கவிதா குமார்")


@pytest.mark.parametrize(
    ("written", "stored"),
    [
        ("98765 43210", "+919876543210"),
        ("09876543210", "+919876543210"),
        ("+91 98765-43210", "+919876543210"),
        ("919876543210", "+919876543210"),
        ("९८७६५४३२१०", "+919876543210"),
        ("044 2345 6789", "+914423456789"),
        ("+44 20 7946 0958", "+442079460958"),
        ("0044 20 7946 0958", "+442079460958"),
        ("12345", None),
        ("98765x3210", None),
        ("+1", None),
    ],
)
def test_phone_numbers(written, stored):
    assert rules.phone(written) == stored


def test_admission_numbers():
    joined = date(2026, 6, 1)
    assert rules.format_number("HS/{year}/", 4, 12, joined) == "HS/2026/0012"
    assert rules.number_key(" hs/ 12 ") == rules.number_key("HS/12")
    with pytest.raises(AppError):
        rules.check_prefix("{month}")


def test_status_follows_the_dates():
    today = date(2026, 6, 10)
    assert rules.status(date(2026, 6, 11), None, today) == "upcoming"
    assert rules.status(date(2026, 6, 10), None, today) == "present"
    assert rules.status(date(2026, 1, 1), today, today) == "present"
    assert rules.status(date(2026, 1, 1), date(2026, 6, 9), today) == "former"


def test_birth_dates():
    today = date(2026, 6, 10)
    for wrong in (today, date(1900, 1, 1)):
        with pytest.raises(AppError):
            rules.check_birth(wrong, today)
    rules.check_birth(date(2026, 6, 9), today)


def test_roll_numbers_skip_those_of_students_who_left():
    assert rules.next_numbers(3, [2]) == [1, 3, 4]
    assert sorted(["A-10", "A-9"], key=rules.natural) == ["A-9", "A-10"]


def test_houses_differ_by_no_more_than_one():
    houses = {uuid4(): 0, uuid4(): 0, uuid4(): 0}
    shared = list(rules.share_out([uuid4() for _ in range(11)], houses).values())
    counts = [shared.count(h) for h in houses]
    assert max(counts) - min(counts) <= 1
