"""Dates, terms and status changes, without a database (FR-001, FR-003, FR-004)."""

from datetime import date
from uuid import uuid4

import pytest

from erp.core.errors import AppError
from erp.modules.academics import rules
from erp.modules.academics.rules import Period

JUNE, APRIL = date(2027, 6, 1), date(2028, 4, 30)


def refused(function, *args) -> AppError:
    with pytest.raises(AppError) as caught:
        function(*args)
    return caught.value


def test_a_year_ends_after_it_starts_and_lasts_at_most_18_months():
    rules.check_year(JUNE, APRIL)
    rules.check_year(JUNE, date(2028, 11, 30))
    assert refused(rules.check_year, JUNE, date(2028, 12, 1)).fields == {"ends_on": "too_long"}
    for end in (JUNE, date(2027, 5, 1)):
        assert refused(rules.check_year, JUNE, end).fields == {"ends_on": "before_start"}


def test_long_years_that_start_on_the_last_day_of_a_month():
    rules.check_year(date(2027, 8, 31), date(2029, 2, 27))
    assert refused(rules.check_year, date(2027, 8, 31), date(2029, 3, 1))


def test_years_that_share_one_day_overlap():
    others = [Period("2027-28", JUNE, APRIL)]
    rules.check_no_overlap(Period("next", date(2028, 5, 1), date(2029, 4, 30)), others)
    error = refused(rules.check_no_overlap, Period("next", APRIL, date(2029, 4, 30)), others)
    assert (error.status, error.code, error.fields) == (409, "dates_overlap", {"name": "2027-28"})


def test_terms_stay_inside_the_year_and_apart_but_may_leave_gaps():
    first = Period("Term 1", JUNE, date(2027, 9, 30))
    second = Period("Term 2", date(2027, 11, 1), APRIL)
    rules.check_terms(JUNE, APRIL, [second, first])
    late = Period("Term 2", date(2027, 11, 1), date(2028, 5, 1))
    assert refused(rules.check_terms, JUNE, APRIL, [first, late]).fields["terms"] == "outside_year"
    touching = Period("Term 2", date(2027, 9, 30), APRIL)
    assert refused(rules.check_terms, JUNE, APRIL, [first, touching]).code == "dates_overlap"
    backwards = Period("Term 1", date(2027, 9, 30), JUNE)
    assert refused(rules.check_terms, JUNE, APRIL, [backwards]).fields["terms"] == "before_start"
    again = Period("term 1", date(2027, 11, 1), APRIL)
    assert refused(rules.check_terms, JUNE, APRIL, [first, again]).fields["terms"] == "same_name"


def test_no_term_is_guessed_in_a_gap():
    a, b = uuid4(), uuid4()
    terms = [(a, JUNE, date(2027, 9, 30)), (b, date(2027, 11, 1), APRIL)]
    assert rules.term_on(terms, JUNE) == a
    assert rules.term_on(terms, date(2027, 9, 30)) == a
    assert rules.term_on(terms, date(2027, 10, 15)) is None
    assert rules.term_on(terms, date(2028, 6, 1)) is None


@pytest.mark.parametrize(
    ("change", "allowed"),
    [
        ("make_current", {"planned", "reopened"}),
        ("reopen", {"closed"}),
        ("close", {"reopened"}),
        ("delete", {"planned"}),
        ("edit", {"planned", "current", "reopened"}),
    ],
)
def test_status_changes(change, allowed):
    for status in ("planned", "current", "closed", "reopened"):
        if status in allowed:
            rules.check_status(change, status)
        else:
            code = "year_closed" if change == "edit" else "status_conflict"
            assert refused(rules.check_status, change, status).code == code
