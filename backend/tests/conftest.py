"""Shared fixtures. Tests use a separate database (erp_test) and create their own customers."""

import os

os.environ.update(
    ERP_ENVIRONMENT="test",
    ERP_DB_NAME="erp_test",
    ERP_PWNED_PASSWORDS_ENABLED="false",
    ERP_UPLOAD_DIR="/tmp/erp-test-uploads",  # noqa: S108
    ERP_LOG_LEVEL="CRITICAL",
    ERP_GOOGLE_CLIENT_ID="test-client",
    ERP_GOOGLE_CLIENT_SECRET="test-secret",
    ERP_PUBLIC_SCHEME="http",
    ERP_BASE_HOST="erp.test",
    ERP_AUTH_HOST="auth.erp.test",
    ERP_COOKIE_SECURE="false",
)

from collections.abc import Iterator
from datetime import timedelta

import pytest

from erp import cli
from erp.adapters import email
from erp.core import clock
from erp.main import create_app
from tests.factories import Mailbox, Message, World


@pytest.fixture(scope="session", autouse=True)
def database() -> None:
    cli.migrate()


@pytest.fixture(scope="session")
def app(database: None):
    return create_app()


@pytest.fixture
def mailbox(monkeypatch: pytest.MonkeyPatch) -> Mailbox:
    box = Mailbox()

    def send(to: str, template: str, language: str, slug: str, **values: str) -> None:
        box.append(Message(to, template, slug, values))

    monkeypatch.setattr(email, "send", send)
    return box


class Time:
    def __init__(self) -> None:
        self.offset = timedelta()
        self.real = clock.now

    def forward(self, **amount: float) -> None:
        self.offset += timedelta(**amount)

    def now(self):
        return self.real() + self.offset


@pytest.fixture
def time(monkeypatch: pytest.MonkeyPatch) -> Time:
    value = Time()
    monkeypatch.setattr(clock, "now", value.now)
    return value


@pytest.fixture
def world(app, mailbox: Mailbox) -> Iterator[World]:
    value = World(app, mailbox)
    value.work()  # jobs left waiting by an earlier test
    mailbox.clear()
    yield value
    value.close()
