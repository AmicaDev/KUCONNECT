"""Staff-facing ticket summary and conversation excerpt, built by rules so they can never invent facts."""
from apps.core.privacy import redact_secrets

EXCERPT_MESSAGES = 6


def _short(text: str, limit: int) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "\u2026"


def conversation_lines(session, limit: int = EXCERPT_MESSAGES) -> list:
    rows = session.messages.filter(superseded=False).order_by("-id")[:limit]
    return [("Student" if m.sender == "USER" else "KU AI", m) for m in reversed(list(rows))]


def conversation_excerpt(session) -> str:
    return "\n".join(f"{who}: {redact_secrets(_short(m.content, 300))}" for who, m in conversation_lines(session))


def build_summary(*, number: str, department_name: str, description: str, session=None) -> str:
    parts = [f"KU SUPPORT TICKET {number}", f"Category: {department_name}",
             f"Student issue: {redact_secrets(_short(description, 400))}"]
    if session is not None:
        rows = list(session.messages.filter(superseded=False).order_by("id"))
        questions = [m for m in rows if m.sender == "USER"][-3:]
        answers = [m for m in rows if m.sender == "ASSISTANT"]
        if questions:
            quoted = "; ".join(f'"{redact_secrets(_short(m.content, 120))}"' for m in questions)
            parts.append(f"Conversation summary: the student asked {len(questions)} recent question(s) in this chat: {quoted}.")
        topics = list(dict.fromkeys(m.topic for m in answers if m.grounded and m.topic))
        if topics:
            parts.append("AI assistance: verified information was provided about: " + "; ".join(topics[:4]) + ".")
        else:
            parts.append("AI assistance: no verified information was found for the student's questions.")
    parts.append("Current state: requires staff action.")
    return "\n".join(parts)
