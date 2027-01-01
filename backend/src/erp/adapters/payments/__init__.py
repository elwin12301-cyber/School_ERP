"""Payment providers, by name."""

from erp.adapters.payments.base import Keys, Provider
from erp.adapters.payments.invented import Invented
from erp.adapters.payments.razorpay import Razorpay
from erp.core.settings import get_settings

_ALL: dict[str, Provider] = {"razorpay": Razorpay(), "invented": Invented()}


def by_name(name: str) -> Provider:
    """Past payments keep their provider, so refunds work after a school changes."""
    if name not in offered():
        raise ValueError("this installation does not use this provider")
    return _ALL[name]


def offered() -> list[str]:
    """A real installation has no invented provider (research R14)."""
    real = get_settings().environment == "production"
    return ["razorpay"] if real else ["razorpay", "invented"]


def fits(name: str, keys: Keys) -> bool:
    """Real money only in a real installation, and test money only elsewhere (FR-029)."""
    wanted = "live" if get_settings().environment == "production" else "test"
    return name in offered() and _ALL[name].kind_of(keys) == wanted
