"""Tiny English/Kiswahili detector. Good enough to route a question; not a general classifier."""
import re

_WORDS = re.compile(r"[a-zA-Z']+")

SWAHILI = frozenset("""
ni ya wa kwa na la za je habari hujambo jambo mambo naweza ninaweza ninawezaje tafadhali asante shukrani
chuo kikuu ada masomo wapi lini gani nini kuomba kulipa malipo mimi yangu unaweza nataka ninataka nipate
vipi hapa huko sana kuhusu ofisi mwanafunzi wanafunzi kozi shahada usajili mwaka muhula bweni maktaba
""".split())

ENGLISH = frozenset("""
the is are how what where do does i my to for of and can when a in on it you me this that with please
""".split())


def detect_language(text: str) -> str:
    """Return 'sw' or 'en'. Ambiguous or very short text defaults to English."""
    words = [w.lower() for w in _WORDS.findall(text or "")]
    sw = sum(w in SWAHILI for w in words)
    en = sum(w in ENGLISH for w in words)
    if sw >= 2 and sw > en:
        return "sw"
    if sw >= 1 and en == 0 and len(words) <= 4:
        return "sw"
    return "en"
