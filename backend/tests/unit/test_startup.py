"""Starting safely: no secrets in errors, and a worker that survives database problems."""

import ssl

import pytest
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from erp import worker
from erp.adapters import email
from erp.core import jobs
from erp.core.settings import EXAMPLE_KEY, Settings


@pytest.fixture(autouse=True)
def no_demo_login(monkeypatch):
    """A developer may have set one on this computer."""
    for name in ("SLUGS", "USERNAME", "PASSWORD"):
        monkeypatch.delenv(f"ERP_DEMO_{name}", raising=False)


def test_production_refuses_example_settings_without_printing_them(monkeypatch):
    monkeypatch.setenv("ERP_ENVIRONMENT", "production")
    monkeypatch.setenv("ERP_ENCRYPTION_KEYS", EXAMPLE_KEY)
    monkeypatch.setenv("ERP_APP_PASSWORD", "very-private")
    with pytest.raises(ValidationError) as caught:
        Settings()
    message = str(caught.value)
    assert "public example value" in message
    assert "very-private" not in message and EXAMPLE_KEY not in message
    assert "input_value" not in message


def test_a_missing_setting_stops_startup(monkeypatch):
    monkeypatch.delenv("ERP_APP_PASSWORD")
    with pytest.raises(ValidationError, match="app_password"):
        Settings()


def test_the_worker_waits_when_the_database_is_unavailable(monkeypatch):
    def unavailable():
        raise OperationalError("claim", {}, Exception("down"))

    monkeypatch.setattr(jobs, "run_next", unavailable)
    assert worker.work_once() == 5
    monkeypatch.setattr(jobs, "run_next", lambda: False)
    assert worker.work_once() == 1
    monkeypatch.setattr(jobs, "run_next", lambda: True)
    assert worker.work_once() == 0


def test_production_refuses_email_without_encryption(monkeypatch):
    for name, value in {
        "ENVIRONMENT": "production",
        "ENCRYPTION_KEYS": "A" * 43 + "=",
        "COOKIE_SECURE": "true",
        "PUBLIC_SCHEME": "https",
        "SMTP_TLS": "false",
    }.items():
        monkeypatch.setenv(f"ERP_{name}", value)
    with pytest.raises(ValidationError, match="ERP_SMTP_TLS"):
        Settings()
    monkeypatch.setenv("ERP_SMTP_TLS", "true")
    assert Settings().smtp_tls


def test_only_named_customers_in_development_get_a_demo_login(monkeypatch):
    for name, value in {
        "ENVIRONMENT": "development",
        "DEMO_SLUGS": "demo, demo2",
        "DEMO_USERNAME": "demo.admin",
        "DEMO_PASSWORD": "shown-on-purpose",
    }.items():
        monkeypatch.setenv(f"ERP_{name}", value)
    assert Settings().demo_login("demo2") == ("demo.admin", "shown-on-purpose")
    assert Settings().demo_login("real-school") is None
    monkeypatch.setenv("ERP_ENVIRONMENT", "test")
    assert Settings().demo_login("demo") is None


def test_production_refuses_a_demo_login(monkeypatch):
    for name, value in {
        "ENVIRONMENT": "production",
        "ENCRYPTION_KEYS": "A" * 43 + "=",
        "COOKIE_SECURE": "true",
        "PUBLIC_SCHEME": "https",
        "SMTP_TLS": "true",
        "DEMO_PASSWORD": "shown-on-purpose",
    }.items():
        monkeypatch.setenv(f"ERP_{name}", value)
    with pytest.raises(ValidationError, match="ERP_DEMO_") as caught:
        Settings()
    assert "shown-on-purpose" not in str(caught.value)


def test_the_mail_server_certificate_is_checked(monkeypatch):
    used = []

    class Server:
        def __init__(self, *args, **kwargs): ...
        def __enter__(self):
            return self

        def __exit__(self, *args): ...
        def starttls(self, *, context=None):
            used.append(context)

        def send_message(self, message): ...

    monkeypatch.setattr(email.smtplib, "SMTP", Server)
    monkeypatch.setattr(email.get_settings(), "smtp_tls", True)
    monkeypatch.setattr(email.get_settings(), "smtp_user", "")
    email.send("a@example.com", "password_reset", "en", "one", name="A", link="x", organization="O")
    assert used[0].verify_mode == ssl.CERT_REQUIRED
    assert used[0].check_hostname
