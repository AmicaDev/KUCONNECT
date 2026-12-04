import logging
from urllib.parse import quote

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail

from . import tokens

logger = logging.getLogger("ku.app")


def _frontend(path: str) -> str:
    return settings.FRONTEND_URL.rstrip("/") + path


def _send(subject: str, body: str, recipient: str) -> bool:
    try:
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [recipient], fail_silently=False)
        return True
    except Exception:  # noqa: BLE001 - never break the request because email failed
        logger.exception("Email delivery failed")
        return False


def send_verification_email(user) -> bool:
    link = _frontend("/verify-email?token=" + quote(tokens.make_verification_token(user), safe=""))
    body = (
        f"Hello {user.display_name},\n\n"
        "Confirm your email address to finish setting up your KU Connect account:\n\n"
        f"{link}\n\n"
        "The link is valid for 3 days. If you did not create an account, ignore this message.\n"
    )
    return _send("Confirm your KU Connect email", body, user.email)


def send_password_reset_email(user) -> bool:
    link = _frontend(
        "/reset-password?uid=" + tokens.encode_uid(user)
        + "&token=" + quote(default_token_generator.make_token(user), safe="")
    )
    body = (
        f"Hello {user.display_name},\n\n"
        "Use this link to choose a new KU Connect password:\n\n"
        f"{link}\n\n"
        "If you did not ask for this, you can ignore the message; your password has not changed.\n"
    )
    return _send("Reset your KU Connect password", body, user.email)
