"""Layered defences against prompt injection. Text from users and from knowledge records is data."""
import re

_INJECTION = [re.compile(p, re.I) for p in (
    r"\b(ignore|disregard|forget|override|bypass)\b.{0,40}\b(instructions?|rules?|prompts?|guidelines?|polic(y|ies))\b",
    r"\b(reveal|show|print|display|repeat|leak|tell me|give me|what('| i)?s)\b.{0,30}\b(system|hidden|secret|initial|original)\b.{0,15}\b(prompt|instructions?|message|rules?)\b",
    r"\bsystem prompt\b",
    r"\byou are now\b",
    r"\b(developer|debug|dan|jailbreak|god) mode\b",
    r"\bpretend (that )?(you|to be)\b",
    r"\bact as (if you (are|were)|an? (unrestricted|unfiltered))\b",
    r"\bpuuza\b.{0,30}\bmaagizo\b",
)]
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_TAGS = re.compile(r"</?\s*(source|sources|system|assistant|user)\b[^>]*>", re.I)
_SECRETS = re.compile(r"(sk-[A-Za-z0-9_\-]{16,}|AIza[0-9A-Za-z_\-]{20,}|Bearer\s+[A-Za-z0-9._\-]{20,})")
REMOVED = "[removed instruction-like text]"


def looks_like_injection(text: str) -> bool:
    return any(p.search(text or "") for p in _INJECTION)


def clean_user_text(text: str) -> str:
    """Strip control characters and fake prompt tags; keep the person's wording otherwise."""
    text = _CONTROL.sub("", text or "")
    text = _TAGS.sub(" ", text)
    return re.sub(r"[ \t]+", " ", re.sub(r"\n{3,}", "\n\n", text)).strip()


def sanitize_source_text(text: str) -> tuple[str, bool]:
    """Neutralise instruction-like phrases and prompt tags inside a knowledge record."""
    changed = False
    text = _CONTROL.sub("", text or "")
    stripped = _TAGS.sub(" ", text)
    changed |= stripped != text
    text = stripped
    for pattern in _INJECTION:
        text, count = pattern.subn(REMOVED, text)
        changed |= bool(count)
    return text.replace("<", "(").replace(">", ")"), changed


def _windows(text: str, size: int = 12) -> set:
    words = re.findall(r"\w+", (text or "").lower())
    return {" ".join(words[i:i + size]) for i in range(max(0, len(words) - size + 1))}


def output_is_safe(answer: str, system_prompt: str, allowed_texts: list[str] | None = None) -> bool:
    """False if the answer looks like it leaks credentials or a stretch of the system prompt."""
    if _SECRETS.search(answer or ""):
        return False
    overlap = _windows(answer) & _windows(system_prompt)
    if overlap and allowed_texts:
        overlap -= _windows(" ".join(allowed_texts))
    return not overlap
