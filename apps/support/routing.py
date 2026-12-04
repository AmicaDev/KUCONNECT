"""Choose a department for a request. Deterministic rules first; a model may suggest only when rules cannot decide.

Staff can always override the department. Django-free apart from the optional model call.
"""
import re

RULES = {
    "finance": {"fee", "fees", "tuition", "pay", "paid", "payment", "payments", "receipt", "balance", "invoice",
                "bursar", "refund", "bank", "ada", "malipo", "arrears", "clearance"},
    "admissions": {"apply", "application", "admission", "admissions", "intake", "requirements", "entry", "admitted",
                   "offer", "enrol", "enroll"},
    "ict": {"portal", "eportal", "password", "login", "log", "wifi", "internet", "email", "account", "system",
            "network", "computer", "website"},
    "registrar": {"registration", "register", "results", "transcript", "timetable", "exam", "exams", "marks",
                  "graduation", "certificate", "semester", "retake", "deferment", "defer", "unit", "units"},
    "library": {"library", "book", "books", "borrow", "journal", "journals", "maktaba"},
    "accommodation": {"hostel", "hostels", "accommodation", "room", "housing", "bweni"},
    "student-affairs": {"complaint", "complain", "welfare", "discipline", "guild", "counselling", "harassment",
                        "clubs", "bullying", "lost", "id"},
}
_WORD = re.compile(r"[a-z']+")


def rule_scores(text: str) -> dict:
    words = set(_WORD.findall((text or "").lower()))
    return {slug: len(words & keys) for slug, keys in RULES.items()}


def rule_route(text: str):
    """The department the keywords point to, or None when nothing or more than one department fits equally."""
    scores = rule_scores(text)
    ranked = sorted(scores.values(), reverse=True)
    best = max(scores, key=scores.get)
    if ranked[0] == 0 or (len(ranked) > 1 and ranked[0] == ranked[1]):
        return None
    return best


def ai_suggest(text: str, slugs: list, provider):
    """Ask a model to pick one department. Returns a slug or None. Any failure returns None."""
    from apps.chatbot.providers import FallbackProvider, ProviderError

    if provider is None or isinstance(provider, FallbackProvider):
        return None
    prompt = ("You route Kampala University support requests. Reply with exactly one word from this list and "
              "nothing else: " + ", ".join(slugs) + ". If you are unsure reply: general.")
    try:
        reply = provider.generate_response(
            [{"role": "user", "content": (text or "")[:1500]}],
            {"system_prompt": prompt, "sources": [], "language": "en", "temperature": 0, "max_tokens": 10})
    except ProviderError:
        return None
    word = re.sub(r"[^a-z\-]", "", reply.text.strip().lower().split()[0] if reply.text.strip() else "")
    return word if word in slugs else None


def route(text: str, slugs: list, provider=None):
    """Return (slug, source). `slugs` are the active department slugs; 'general' is the safe default."""
    choice = rule_route(text)
    if choice in slugs:
        return choice, "rules"
    suggestion = ai_suggest(text, slugs, provider)
    if suggestion in slugs:
        return suggestion, "ai"
    return ("general" if "general" in slugs else slugs[0]), "rules"
