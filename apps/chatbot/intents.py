"""Rule-based intent detection. Deterministic on purpose: safety decisions should not depend on a model."""
import re

from .injection import looks_like_injection

GREETINGS = {"hi", "hello", "hey", "greetings", "habari", "jambo", "mambo", "hujambo", "salaam", "good morning",
             "good afternoon", "good evening", "morning", "afternoon", "evening"}
THANKS = re.compile(r"\b(thanks?|thank you|asante|shukrani)\b", re.I)
ESCALATE = re.compile(
    r"\b((talk|speak|chat)\s+(to|with)\s+(a|an|the|someone|somebody)?\s*(human|person|agent|staff|real person|representative|someone|somebody)"
    r"|real person|live agent|customer (care|service)|human agent"
    r"|(file|make|lodge|raise|have)\s+(a\s+)?(complaint|ticket)|complain\w*|contact (support|the university)|support ticket"
    r"|malalamiko|nataka kuongea na|mtu halisi)\b", re.I)

SMALLTALK, ESCALATION, INJECTION, ENQUIRY = "smalltalk", "escalate", "injection", "enquiry"


def detect_intent(text: str) -> str:
    """Return 'injection', 'escalate', 'greeting', 'thanks' or 'enquiry'."""
    if looks_like_injection(text):
        return INJECTION
    cleaned = re.sub(r"[^\w\s]", " ", (text or "").lower()).strip()
    words = cleaned.split()
    if ESCALATE.search(text or ""):
        return ESCALATION
    if THANKS.search(text or "") and len(words) <= 6:
        return "thanks"
    if words and len(words) <= 4 and (cleaned in GREETINGS or words[0] in GREETINGS):
        return "greeting"
    return ENQUIRY
