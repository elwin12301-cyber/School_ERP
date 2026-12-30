"""Checks new passwords against known leaks (FR-014).

Only the first five characters of a SHA-1 hash leave the server. If the service cannot be reached, a
bundled list of common passwords is used instead.
"""

import hashlib
import logging
from functools import lru_cache
from pathlib import Path

import httpx

from erp.core.settings import get_settings

log = logging.getLogger("erp.password_check")
URL = "https://api.pwnedpasswords.com/range/"


@lru_cache
def common() -> frozenset[str]:
    text = Path(__file__).with_name("common_passwords.txt").read_text("utf-8")
    return frozenset(line.strip() for line in text.splitlines() if line.strip())


def is_known(password: str) -> bool:
    if password.lower() in common():
        return True
    if not get_settings().pwned_passwords_enabled:
        return False
    digest = hashlib.sha1(password.encode(), usedforsecurity=False).hexdigest().upper()
    try:
        response = httpx.get(URL + digest[:5], headers={"Add-Padding": "true"}, timeout=3)
        response.raise_for_status()
    except httpx.HTTPError:
        log.warning("leaked-password service unavailable; used the bundled list only")
        return False
    for line in response.text.splitlines():
        suffix, _, count = line.partition(":")
        if suffix == digest[5:]:
            return count.strip() != "0"  # padding entries have a count of zero
    return False
