"""Operator commands. Everyone who uses them must state who they are and why."""

import argparse
import getpass
import sys
from pathlib import Path

from alembic import command
from alembic.config import Config

from erp.core.errors import AppError
from erp.core.tenancy import tenant_transaction
from erp.modules.access import public as access
from erp.modules.audit.public import Actor, Event, record
from erp.modules.identity import accounts, operator
from erp.modules.organizations.public import PLATFORM_ID

ROOT = Path(__file__).resolve().parents[2]


def migrate() -> None:
    command.upgrade(Config(str(ROOT / "alembic.ini")), "head")


def create_platform_admin(name: str, username: str, email: str | None, by: str, why: str) -> str:
    with tenant_transaction(PLATFORM_ID) as db:
        user = accounts.create(db, name, username, email)
        role = access.role_by_key(db, access.PLATFORM_ADMINISTRATOR)
        assigned = access.assign(db, user.id, role, access.ORGANIZATION, None)
        actor = Actor("system", f"Operator: {by}")
        values = {"full_name": name, "username": username, "reason": why}
        record(db, actor, Event("user.created", "success", "user", user.id, new=values))
        record(db, actor, access.assignment_event("assignment.created", assigned, name))
        return accounts.issue_temporary_password(db, user)


def deactivate_platform_admin(username: str, by: str, why: str) -> None:
    with tenant_transaction(PLATFORM_ID) as db:
        user_id = operator.deactivate(db, username)
        values = {"status": "inactive", "reason": why}
        actor = Actor("system", f"Operator: {by}")
        record(db, actor, Event("user.deactivated", "success", "user", user_id, new=values))


def reset_platform_admin_mfa(username: str, by: str, why: str) -> None:
    with tenant_transaction(PLATFORM_ID) as db:
        user_id = operator.reset_mfa(db, username)
        actor = Actor("system", f"Operator: {by}")
        event = Event("mfa.admin_reset", "success", "user", user_id, new={"reason": why})
        record(db, actor, event)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="erp")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("migrate", help="update the database structure")
    names = ("create-platform-admin", "deactivate-platform-admin", "reset-platform-admin-mfa")
    for name in names:
        sub = commands.add_parser(name)
        for option in ("--username", "--operator", "--reason"):
            sub.add_argument(option)
        if name == "create-platform-admin":
            sub.add_argument("--name")
            sub.add_argument("--email")
    options = parser.parse_args(argv)

    if options.command == "migrate":
        migrate()
        return

    def value(attribute: str, question: str) -> str:
        answer = getattr(options, attribute) or input(f"{question}: ").strip()
        if not answer:
            sys.exit(f"{question} is required")
        return str(answer)

    username = value("username", "Platform administrator's username")
    by = value("operator", f"Your name (signed in as {getpass.getuser()})")
    why = value("reason", "Reason")
    try:
        if options.command == "create-platform-admin":
            name = value("name", "Platform administrator's full name")
            password = create_platform_admin(name, username, options.email, by, why)
            print("Temporary password, valid for 72 hours and shown only once:")
            print(password)
        elif options.command == "deactivate-platform-admin":
            deactivate_platform_admin(username, by, why)
            print("Deactivated.")
        else:
            reset_platform_admin_mfa(username, by, why)
            print("MFA removed. It must be set up again at the next sign-in.")
    except AppError as error:
        sys.exit(f"Refused: {error.code}")


if __name__ == "__main__":
    main()
