"""Errors that become API responses. `code` is stable; the text comes from locale files."""

import json
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from erp.modules.audit.public import Event

LOCALES = Path(__file__).resolve().parents[3] / "locales"


@lru_cache
def messages(language: str, name: str) -> dict[str, str]:
    path = LOCALES / language / f"{name}.json"
    if not path.exists():
        path = LOCALES / "en" / f"{name}.json"
    data: dict[str, str] = json.loads(path.read_text("utf-8"))
    return data


class AppError(Exception):
    """A refused request.

    keep: commit the work done so far, for example a counted failed sign-in.
    event: an audit event saved separately, after the request's own work is rolled back.
    """

    def __init__(
        self,
        status: int,
        code: str,
        *,
        fields: dict[str, str] | None = None,
        keep: bool = False,
        event: Event | None = None,
        clear_cookie: bool = False,
    ) -> None:
        super().__init__(code)
        self.status = status
        self.code = code
        self.fields = fields or {}
        self.keep = keep
        self.event = event
        self.clear_cookie = clear_cookie


def not_found() -> AppError:
    return AppError(404, "not_found")


def invalid(field: str, reason: str) -> AppError:
    return AppError(422, "invalid", fields={field: reason})


def conflict(code: str, **fields: str) -> AppError:
    return AppError(409, code, fields=fields)
