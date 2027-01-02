"""What payments may use of admissions (research R5)."""

from erp.modules.admissions.online import register_online
from erp.modules.admissions.paying import (
    Payee,
    enter,
    lock,
    mine,
    names,
    price,
    record,
    settle_late,
)

__all__ = [
    "Payee",
    "enter",
    "lock",
    "mine",
    "names",
    "price",
    "record",
    "register_online",
    "settle_late",
]
