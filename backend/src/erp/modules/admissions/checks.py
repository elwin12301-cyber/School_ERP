"""Comparing an application with what its class asks. A check never refuses by itself (FR-013)."""

from datetime import date
from typing import Any

from erp.modules.admissions.models import Application, RoundClass
from erp.modules.students import public as students


def age_in_months(born_on: date, on: date) -> int:
    """Completed months."""
    months = (on.year - born_on.year) * 12 + on.month - born_on.month
    return months - (on.day < born_on.day)


def missing_documents(asked: RoundClass, kinds: set[str]) -> list[str]:
    return [kind for kind in asked.documents if kind not in kinds]


def run(
    row: Application, asked: RoundClass, kinds: set[str], overrides: dict[str, str]
) -> list[dict[str, Any]]:
    """The checks that the class has, each with its outcome. `overrides` are reasons by check."""
    found: list[tuple[str, str, str, str]] = []
    low, high = asked.min_age_months, asked.max_age_months
    if asked.reference_date and (low is not None or high is not None) and row.born_on:
        months = age_in_months(row.born_on, asked.reference_date)
        met = (low is None or months >= low) and (high is None or months <= high)
        wanted = f"{'' if low is None else low}-{'' if high is None else high}"
        found.append(("age", "met" if met else "not_met", wanted, str(months)))
    if asked.previous_class:
        given = row.previous_class or ""
        same = students.search_form(given) == students.search_form(asked.previous_class)
        outcome = "not_known" if not given else "met" if same else "not_met"
        found.append(("previous_class", outcome, asked.previous_class, given))
    if asked.documents:
        outcome = "not_met" if missing_documents(asked, kinds) else "met"
        present = ",".join(kind for kind in asked.documents if kind in kinds)
        found.append(("documents", outcome, ",".join(asked.documents), present))
    return [
        {
            "check": check,
            "outcome": outcome,
            "wanted": wanted,
            "found": shown,
            "override_reason": overrides.get(check),
        }
        for check, outcome, wanted, shown in found
    ]
