import re

_NON_WORD = re.compile(r"[^\w\s]", re.UNICODE)
_SPACES = re.compile(r"\s+")
# Square-bracket text containing letters, such as [VERIFIED EMAIL] or [Date], is treated as an
# unfilled template placeholder. Markdown links "[text](url)" and references like "[1]" are not.
_PLACEHOLDER = re.compile(r"\[(?=[^\]\n]*[A-Za-z])[^\]\n]{2,80}\](?!\()")


def normalize_text(value: str) -> str:
    """Lower-case, strip punctuation and collapse spaces. Used for duplicate detection."""
    return _SPACES.sub(" ", _NON_WORD.sub(" ", (value or "").lower())).strip()[:500]


def contains_placeholder(*values: str) -> bool:
    return any(_PLACEHOLDER.search(value or "") for value in values)
