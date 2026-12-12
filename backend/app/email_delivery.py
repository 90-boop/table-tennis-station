"""Small SMTP sender for one-time account actions. Secrets stay on the API."""
from email.message import EmailMessage
from urllib.parse import urlsplit
import os
import smtplib
import ssl

from .security import APP_ENV


def _mail_settings() -> dict[str, object] | None:
    host = os.getenv("SMTP_HOST", "").strip()
    username = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "")
    from_email = os.getenv("SMTP_FROM_EMAIL", "").strip()
    if not all((host, username, password, from_email)):
        return None
    try:
        port = int(os.getenv("SMTP_PORT", "587"))
    except ValueError:
        return None
    if not 1 <= port <= 65535:
        return None
    use_ssl = os.getenv("SMTP_USE_SSL", "false").strip().lower() == "true"
    return {
        "host": host,
        "port": port,
        "username": username,
        "password": password,
        "from_email": from_email,
        "from_name": os.getenv("SMTP_FROM_NAME", "Table Tennis Station").strip() or "Table Tennis Station",
        "use_ssl": use_ssl,
    }


def require_email_delivery() -> None:
    if not _mail_settings():
        raise RuntimeError("Configure SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD and SMTP_FROM_EMAIL on the API.")
    public_url = os.getenv("APP_PUBLIC_URL", "").strip()
    parsed = urlsplit(public_url)
    if not parsed.scheme or not parsed.netloc or parsed.path or parsed.query or parsed.fragment:
        raise RuntimeError("Set APP_PUBLIC_URL to the public app origin without a path.")
    if APP_ENV == "production" and parsed.scheme != "https":
        raise RuntimeError("APP_PUBLIC_URL must use HTTPS in production.")


def action_url(action: str, token: str) -> str:
    public_url = os.getenv("APP_PUBLIC_URL", "").strip()
    if not public_url and APP_ENV != "production":
        public_url = os.getenv("FRONTEND_ORIGINS", "http://localhost:3000").split(",")[0].strip()
    return f"{public_url.rstrip('/')}/{action}#{token}"


def send_action_email(*, recipient: str, action: str, token: str) -> bool:
    settings = _mail_settings()
    if not settings:
        return False
    if action == "verify-email":
        subject = "Confirm your Table Tennis Station email"
        intro = "Confirm that this email address belongs to you to finish creating your player account."
    else:
        subject = "Reset your Table Tennis Station password"
        intro = "Use this link to choose a new password for your player account."
    link = action_url(action, token)
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = f"{settings['from_name']} <{settings['from_email']}>"
    message["To"] = recipient
    message.set_content(
        f"{intro}\n\n{link}\n\n"
        "This one-time link expires in 30 minutes. If you did not request it, you can ignore this email."
    )
    context = ssl.create_default_context()
    if settings["use_ssl"]:
        with smtplib.SMTP_SSL(settings["host"], settings["port"], timeout=15, context=context) as server:
            server.login(settings["username"], settings["password"])
            server.send_message(message)
    else:
        with smtplib.SMTP(settings["host"], settings["port"], timeout=15) as server:
            server.ehlo()
            server.starttls(context=context)
            server.ehlo()
            server.login(settings["username"], settings["password"])
            server.send_message(message)
    return True
