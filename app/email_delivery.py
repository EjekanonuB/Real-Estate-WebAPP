import os
import smtplib
import ssl
from email.message import EmailMessage


def send_account_email(recipient: str, subject: str, text_body: str, html_body: str) -> None:
    host = os.getenv("SMTP_HOST")
    sender = os.getenv("SMTP_FROM")
    if not host or not sender:
        raise RuntimeError("SMTP_HOST and SMTP_FROM must be configured to send account email")

    port = int(os.getenv("SMTP_PORT", "587"))
    timeout = 15
    use_ssl = os.getenv("SMTP_USE_SSL", "false").lower() in {"1", "true", "yes"}
    use_starttls = os.getenv("SMTP_USE_STARTTLS", "true").lower() in {
        "1",
        "true",
        "yes",
    }
    if os.getenv("APP_ENV", "development").lower() == "production" and not (
        use_ssl or use_starttls
    ):
        raise RuntimeError("Production SMTP delivery must use TLS")
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = recipient
    message.set_content(text_body)
    message.add_alternative(html_body, subtype="html")

    if use_ssl:
        with smtplib.SMTP_SSL(
            host, port, timeout=timeout, context=ssl.create_default_context()
        ) as server:
            _authenticate(server)
            server.send_message(message)
        return

    with smtplib.SMTP(host, port, timeout=timeout) as server:
        server.ehlo()
        if use_starttls:
            server.starttls(context=ssl.create_default_context())
            server.ehlo()
        _authenticate(server)
        server.send_message(message)


def _authenticate(server: smtplib.SMTP) -> None:
    username = os.getenv("SMTP_USERNAME")
    password = os.getenv("SMTP_PASSWORD")
    if username:
        if not password:
            raise RuntimeError("SMTP_PASSWORD is required when SMTP_USERNAME is set")
        server.login(username, password)
