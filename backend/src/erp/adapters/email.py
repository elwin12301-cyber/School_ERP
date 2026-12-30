"""Outgoing email. Text comes from locale files and always shows the organization's address."""

import smtplib
import ssl
from email.message import EmailMessage

from erp.core.errors import messages
from erp.core.settings import get_settings


def send(to: str, template: str, language: str, slug: str, **values: str) -> None:
    settings = get_settings()
    texts = messages(language, "emails")
    values["address"] = settings.organization_url(slug)
    message = EmailMessage()
    message["From"] = settings.email_from
    message["To"] = to
    # Header values must stay on one line whatever the organization is called.
    message["Subject"] = " ".join(texts[f"{template}.subject"].format(**values).split())
    message.set_content(
        texts[f"{template}.body"].format(**values) + "\n\n" + texts["footer"].format(**values)
    )
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
        if settings.smtp_tls:
            smtp.starttls(context=ssl.create_default_context())
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password.get_secret_value())
        smtp.send_message(message)
