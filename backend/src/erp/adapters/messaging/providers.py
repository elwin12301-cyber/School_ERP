"""The providers that can be chosen. A real one is added here when a school has an account."""

from erp.adapters.messaging.base import Provider
from erp.adapters.messaging.invented import Invented
from erp.core.settings import get_settings


def available() -> dict[str, Provider]:
    invented: dict[str, Provider] = {"invented": Invented()}
    return invented if get_settings().environment != "production" else {}
