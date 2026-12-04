"""Redaction helpers. Pure functions, no Django imports."""
import re

_SECRET_PHRASE = re.compile(r"(?i)\b(password|passcode|passwd|pin|otp|token|secret|api[ _-]?key)\b\s*(?:is|was|=|:)?\s*\S+")
_KEY_PATTERN = re.compile(r"(sk-[A-Za-z0-9_\-]{16,}|AIza[0-9A-Za-z_\-]{20,}|Bearer\s+[A-Za-z0-9._\-]{20,})")
_EMAIL = re.compile(r"[\w.+\-]+@[\w\-]+\.[\w.\-]+")
_PHONE = re.compile(r"(?<![\w/])\+?\d[\d\s().\-]{7,}\d(?![\w/])")
_LONG_NUMBER = re.compile(r"\b\d{6,}\b")
_ID_LIKE = re.compile(r"\b(?=[A-Za-z0-9/\-]*\d)[A-Za-z0-9]+(?:[/\-][A-Za-z0-9]+){2,}\b")


def redact_secrets(text: str) -> str:
    """Remove passwords, PINs, tokens and API keys. Used before text is shown to staff."""
    text = _KEY_PATTERN.sub("[removed]", text or "")
    return _SECRET_PHRASE.sub("[removed]", text)


def redact_personal(text: str) -> str:
    """Also remove emails, phone numbers and student-number-like identifiers.

    Used for text kept in aggregate lists such as knowledge gaps, where no one should be identifiable.
    """
    text = redact_secrets(text)
    text = _EMAIL.sub("[email]", text)
    text = _ID_LIKE.sub("[id]", text)
    text = _PHONE.sub("[number]", text)
    return _LONG_NUMBER.sub("[number]", text)
