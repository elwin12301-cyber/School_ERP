"""Validated settings. The application refuses to start if a required value is missing."""

from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from cryptography.fernet import Fernet
from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

EXAMPLE_KEY = "ZGV2LW9ubHktZXhhbXBsZS1rZXktMzItYnl0ZXMhISE="


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="ERP_",
        extra="ignore",
        hide_input_in_errors=True,  # the values include passwords and keys
    )

    environment: Literal["development", "test", "production"] = "production"

    db_host: str
    db_port: int = 5432
    db_name: str = "erp"
    owner_password: SecretStr | None = None  # needed only by migrations
    app_password: SecretStr
    platform_password: SecretStr
    db_pool_size: int = 10

    encryption_keys: SecretStr  # comma-separated, newest first

    public_scheme: Literal["http", "https"] = "https"
    base_host: str
    auth_host: str
    cookie_secure: bool = True

    google_client_id: str = ""
    google_client_secret: SecretStr = SecretStr("")
    google_authorize_url: str = "https://accounts.google.com/o/oauth2/v2/auth"
    google_token_url: str = "https://oauth2.googleapis.com/token"  # noqa: S105
    google_keys_url: str = "https://www.googleapis.com/oauth2/v3/certs"

    smtp_host: str
    smtp_port: int = 25
    smtp_user: str = ""
    smtp_password: SecretStr = SecretStr("")
    smtp_tls: bool = False
    email_from: str = "School ERP <no-reply@example.com>"

    clamav_host: str
    clamav_port: int = 3310
    upload_dir: Path
    pwned_passwords_enabled: bool = True

    # Fills in the sign-in page of demonstration customers. Anyone who opens the page can read it.
    demo_slugs: str = ""  # comma-separated
    demo_username: str = ""
    demo_password: SecretStr = SecretStr("")

    session_history_days: int = 365
    log_level: str = "INFO"

    @model_validator(mode="after")
    def check(self) -> Self:
        keys = self.fernet_keys()
        for key in keys:
            Fernet(key)
        if self.environment == "production":
            if self.demo_slugs or self.demo_username or self.demo_password.get_secret_value():
                raise ValueError("production refuses ERP_DEMO_ settings")
            if EXAMPLE_KEY in keys:
                raise ValueError("ERP_ENCRYPTION_KEYS still has the public example value")
            if not self.cookie_secure or self.public_scheme != "https":
                raise ValueError("production requires https and secure cookies")
            if not self.smtp_tls:  # emails carry invitation and reset links
                raise ValueError("production requires ERP_SMTP_TLS=true")
        return self

    def fernet_keys(self) -> list[str]:
        return [k.strip() for k in self.encryption_keys.get_secret_value().split(",") if k.strip()]

    def demo_login(self, slug: str) -> tuple[str, str] | None:
        """The login to fill in, only for the named customers and only in development."""
        password = self.demo_password.get_secret_value()
        named = slug in [s.strip() for s in self.demo_slugs.split(",") if s.strip()]
        if self.environment != "development" or not (named and self.demo_username and password):
            return None
        return self.demo_username, password

    @property
    def cookie_name(self) -> str:
        return "__Host-session" if self.cookie_secure else "session"

    def origin(self, host: str) -> str:
        return f"{self.public_scheme}://{host}"

    def organization_url(self, slug: str) -> str:
        return self.origin(f"{slug}.{self.base_host}")

    def database_url(self, role: Literal["owner", "app", "platform"]) -> URL:
        secret = {
            "owner": self.owner_password,
            "app": self.app_password,
            "platform": self.platform_password,
        }[role]
        if secret is None:
            raise ValueError(f"no password configured for erp_{role}")
        return URL.create(
            "postgresql+psycopg",
            f"erp_{role}",
            secret.get_secret_value(),
            self.db_host,
            self.db_port,
            self.db_name,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # values come from the environment
