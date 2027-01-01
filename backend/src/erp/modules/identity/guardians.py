"""Accounts of guardians and the codes in their letters (feature 007, research R1 and R2).

A public part of identity, used only by the portal. It is apart from `public.py` because it needs
the request, which in turn needs `public.py`.
"""

import secrets
import unicodedata
from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select

from erp.core import clock
from erp.core.errors import AppError
from erp.core.request_context import Context
from erp.modules.identity import (
    accounts,
    guessing_limits,
    mfa,
    passwords,
    sessions,
    sign_in,
    user_tokens,
)
from erp.modules.identity import public as identity
from erp.modules.identity.models import Session, User
from erp.modules.identity.sessions import device_label
from erp.modules.identity.tokens import hash_token

PURPOSE = "guardian_letter"
LENGTH = 12
MAX_WRONG = 5


def _username(ctx: Context, full_name: str) -> str:
    """Short and easy to type. It tells nothing about the child."""
    plain = unicodedata.normalize("NFKD", full_name).encode("ascii", "ignore").decode()
    first = "".join(c for c in (plain.split() or [""])[0].lower() if c.isalnum())[:20]
    while True:
        wanted = f"{first if len(first) > 2 else 'family'}.{secrets.randbelow(9000) + 1000}"
        taken = select(User.id).where(func.lower(User.username) == wanted)
        if ctx.db.scalar(taken) is None:
            return wanted


def create(ctx: Context, full_name: str) -> UUID:
    username = _username(ctx, full_name)
    return accounts.create(ctx.db, full_name, username, None, kind="guardian").id


def last_sign_ins(ctx: Context, user_ids: set[UUID]) -> dict[UUID, datetime]:
    query = (
        select(Session.user_id, func.max(Session.created_at))
        .where(Session.user_id.in_(user_ids))
        .group_by(Session.user_id)
    )
    return {user_id: at for user_id, at in ctx.db.execute(query)}


def issue_letter(ctx: Context, user_id: UUID, full_name: str) -> tuple[str, str, datetime]:
    """Username, code and last day of a new letter. An earlier unused one stops working."""
    user = ctx.db.scalars(
        select(User).where(User.id == user_id, User.kind == "guardian").with_for_update()
    ).one()
    user.full_name = full_name
    code = "".join(secrets.choice(mfa.ALPHABET) for _ in range(LENGTH))
    user_tokens.issue(ctx.db, user, PURPOSE, None, code)
    shown = "-".join(code[i : i + 4] for i in range(0, LENGTH, 4))
    return user.username, shown, clock.now() + user_tokens.LIFETIMES[PURPOSE]


def close(ctx: Context, user_id: UUID) -> None:
    """Nothing is left to see: the letter stops working and every device is signed out."""
    user_tokens.revoke(ctx.db, ctx.db.get_one(User, user_id), PURPOSE)
    sessions.end(ctx.db, "access_removed", user_id=user_id)


def _plain(code: str) -> str:
    return "".join(c for c in code.lower() if c.isalnum())


def letter_owner(ctx: Context, code: str) -> UUID:
    """Whose letter it is. Every wrong code counts against the address that sent it.

    A letter has its own limit: five wrong tries end it (see `wrong_digits`).
    """
    guessing_limits.check_address(ctx.db, ctx.ip)
    try:
        _, user = user_tokens.find(ctx.db, hash_token(_plain(code)), PURPOSE)
    except AppError:
        raise _wrong(ctx, code, None) from None
    return user.id


def _wrong(ctx: Context, code: str, user_id: UUID | None) -> AppError:
    device = device_label(ctx.user_agent)
    guessing_limits.record(ctx.db, f"letter:{_plain(code)}", user_id, ctx.ip, device, False)
    return AppError(400, "invalid_letter", keep=True)


def wrong_digits(ctx: Context, code: str) -> AppError:
    """After five wrong tries the letter stops working for good."""
    token, user = user_tokens.find(ctx.db, hash_token(_plain(code)), PURPOSE)
    token.wrong_tries += 1
    if token.wrong_tries >= MAX_WRONG:
        token.revoked_at = clock.now()
    ctx.db.flush()
    return _wrong(ctx, code, user.id)


def use_letter(ctx: Context, code: str, password: str, username: str | None) -> bool:
    """Save the password and sign in. True if the letter replaced a forgotten password."""
    token, user = user_tokens.find(ctx.db, hash_token(_plain(code)), PURPOSE)
    if username:
        user.username = username
    passwords.check_new(password, user, "password")
    replaced = user.status == "active"
    if replaced:  # staff checked who was asking, so nothing of the earlier sign-in remains
        identity.remove_mfa(ctx.db, user.id)
    passwords.save(ctx.db, user, password)
    sessions.end(ctx.db, "password_reset", user_id=user.id)
    guessing_limits.clear(ctx.db, user.username)
    user.status, token.used_at = "active", clock.now()
    ctx.db.flush()
    sign_in.begin(ctx, user, "password")
    return replaced


__all__ = [
    "close",
    "create",
    "issue_letter",
    "last_sign_ins",
    "letter_owner",
    "use_letter",
    "wrong_digits",
]
