"""Whether a school takes online payments. Payments says so; admissions does not know payments."""

from collections.abc import Callable
from uuid import UUID

from erp.core.request_context import Context

_open: list[Callable[[Context, UUID], bool]] = []


def register_online(open_for: Callable[[Context, UUID], bool]) -> None:
    _open[:] = [open_for]


def online_open(ctx: Context, school_id: UUID) -> bool:
    return bool(_open) and _open[0](ctx, school_id)
