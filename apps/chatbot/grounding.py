"""Support scoring and fact checking. Deterministic, no model involved.

The score says how well retrieved records cover the question. It is a relative signal used to decide
whether to answer, ask for clarification or hand over. It is NOT a probability of being correct.
"""
import re
from dataclasses import dataclass, field

from apps.knowledge_base.text import normalize_text

STOPWORDS = frozenset("""
a an the is are was were be been am do does did have has had i me my mine we our you your it its he she they them
their this that these those there here to of in on at for from with about as by and or but if so than then
what which who whom whose when where why how much many can could would should will shall may might
please tell know want wanted need like help get give show let also just any some really very
make understand explain clarify summarize summary saying say teach mean means meaning
hi hello hey thanks thank
ni ya wa kwa na la za je kuhusu gani nini wapi lini vipi tafadhali naweza ninaweza nataka ninataka mimi yangu
unaweza hapa huko sana
""".split())

SYNONYMS = {
    "cost": "fee",
    "price": "fee",
    "charge": "fee",
    "charges": "fee",
    "amount": "fee",
    "tuition": "fee",
    "fees": "fee",
    "timetable": "schedule",
    "timetables": "schedule",
    "payment": "pay",
    "paying": "pay",
    "paid": "pay",
    "malipo": "pay",
    "kulipa": "pay",
}
_WORD = re.compile(r"[a-z0-9']+")


def stem(token: str) -> str:
    token = SYNONYMS.get(token, token)
    for suffix in ("ing", "ed", "es", "s"):
        if len(token) > len(suffix) + 2 and token.endswith(suffix):
            token = token[: -len(suffix)]
            break
    return SYNONYMS.get(token, token)


def significant_terms(text: str) -> list[str]:
    """Meaningful lower-case words of a question, in order, without duplicates."""
    seen, terms = set(), []
    for word in _WORD.findall(normalize_text(text)):
        if word not in STOPWORDS and len(word) > 1 and word not in seen:
            seen.add(word)
            terms.append(word)
    return terms


def _stems(text: str) -> set:
    return {stem(w) for w in _WORD.findall(normalize_text(text))}


def support_score(terms: list[tuple[str, float]], title: str, body: str, keywords: str = "",
                  exact: bool = False) -> float:
    """Score 0..1. `terms` are (word, weight); the current message's words weigh more than context words."""
    if not terms:
        return 0.0
    doc = _stems(f"{title} {keywords} {body}")
    total = sum(w for _, w in terms)
    covered = sum(w for t, w in terms if stem(t) in doc)
    coverage = covered / total
    heavy = [t for t, w in terms if w >= 1.0]
    all_current = bool(heavy) and all(stem(t) in doc for t in heavy)
    return round(min(1.0, 0.7 * coverage + 0.15 * all_current + 0.15 * exact), 4)


def band_for(score: float, high: float, medium: float, low: float) -> str:
    if score >= high:
        return "high"
    if score >= medium:
        return "medium"
    return "low" if score >= low else "very_low"


# ------------------------------------------------------------------ fact checking
_LIST_MARKER = re.compile(r"(?m)^\s*(\d+[.)]|[-*\u2022])\s+")
_EMAIL = re.compile(r"[\w.+\-]+@[\w\-]+\.[\w.\-]+")
_URL = re.compile(r"(?:https?://|www\.)[^\s)>\]]+", re.I)
_DIGITS = re.compile(r"\d+")


def _numbers(text: str) -> set:
    text = _LIST_MARKER.sub("", text or "")
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)  # 1,500,000 -> 1500000
    return {g.lstrip("0") or "0" for g in _DIGITS.findall(text) if len((g.lstrip("0") or "0")) >= 3}


def _links(text: str) -> set:
    return {re.sub(r"^(https?://)?(www\.)?", "", m.rstrip(".,;:"), flags=re.I).lower().rstrip("/")
            for m in _URL.findall(text or "")}


def _emails(text: str) -> set:
    return {m.lower().rstrip(".") for m in _EMAIL.findall(text or "")}


@dataclass
class CheckResult:
    ok: bool
    unsupported: list = field(default_factory=list)


def check_answer(answer: str, source_texts: list[str], user_text: str = "") -> CheckResult:
    """Every email, link and number of 3+ digits in the answer must come from the sources or the question.

    Limitation: one- and two-digit numbers and personal names are not checked here; the system prompt
    forbids inventing them.
    """
    allowed_blob = " ".join([*source_texts, user_text])
    unsupported = []
    for label, extract in (("number", _numbers), ("email", _emails), ("link", _links)):
        for claim in sorted(extract(answer) - extract(allowed_blob)):
            unsupported.append(f"{label}: {claim}")
    return CheckResult(ok=not unsupported, unsupported=unsupported)
