"""The enquiry pipeline: validate -> language -> intent -> context -> retrieve -> score -> decide ->
generate -> check -> reply. Every step that can fail has a safe, honest fallback."""
import hashlib
import json
import logging
import re
import time
from dataclasses import dataclass, field

from django.conf import settings
from django.core.cache import cache
from rest_framework.exceptions import ValidationError

from apps.conversations.models import ChatMessage, ChatSession
from apps.knowledge_base.retrieval import classify_query_doc_intent, search_document_chunks, search_public
from apps.knowledge_base.text import normalize_text

from . import canned, grounding, injection
from .intents import ENQUIRY, ESCALATION, INJECTION, detect_intent
from .language import detect_language
from .models import AIProviderLog, AISettings
from .prompts import CS_TUTOR_SYSTEM_PROMPT, DEFAULT_SYSTEM_PROMPT, TIMETABLE_PROSE_RULES
from .providers import (
    AIProvider,
    FallbackProvider,
    GeminiProvider,
    OpenAIProvider,
    ProviderError,
    extract_text,
)

logger = logging.getLogger("ku.ai")
security_log = logging.getLogger("ku.security")

_PRONOUNS = re.compile(r"\b(it|its|that|this|they|them|their|there|those|these|hiyo|huo|hilo|hiki|hizo|yake|wake|lake)\b", re.I)
_CONNECTOR = re.compile(r"^\s*(and|also|what about|how about|vipi kuhusu|na)\b", re.I)
_CS_KEYWORDS = re.compile(
    r"\b(python|c\+\+|cpp|\bc\b|c#|javascript|typescript|js|ts|java|vb\.?net|visual\s+basic|php|sql|mysql|postgres|postgresql|sqlite|database|"
    r"query|select\s+from|join|primary\s+key|foreign\s+key|normali[sz]ation|1nf|2nf|3nf|crud|"
    r"loop|loops|for\s+loop|while\s+loop|if\s+else|function|functions|method|methods|class|classes|object|objects|array|arrays|list|lists|dict|dictionary|"
    r"hashmap|string|strings|variable|variables|operator|operators|recursion|algorithm|algorithms|binary\s+search|sort|sorting|stack|queue|linked\s+list|tree|graph|big\s*o|"
    r"pointer|pointers|struct|structs|malloc|memory|compiler|code|syntax|program|programs|programming|debug|error|exception|traceback|async|promise|git|"
    r"atm|sum\s+of|area\s+of|triangle|circle|circumference|square|perimeter|factorial|fibonacci|palindrome|prime\s+number|"
    r"html|css|react|django|flask|api|http|json|oop|object\s+orient\w*|inheritance|polymorphism|encapsulation|abstraction|erd|schema|tcp|ip|dns|network|operating\s+system|thread|process|deadlock)\b",
    re.I,
)
_INLINE_QUIZ_RE = re.compile(r"\b(quiz|practice\s+test|test\s+me|3-question\s+quiz|mcq)\b", re.I)
_ACADEMIC_GENERAL_KEYWORDS = re.compile(
    r"\b(explain|what\s+is|define|how\s+does|example|compare|difference\s+between|write\s+a|solve|"
    r"calculate|math|algebra|calculus|statistics|physics|chemistry|biology|secondary|olevel|alevel|study\s+tips)\b",
    re.I,
)
_VARIATION_KEYWORDS = re.compile(
    r"\b(fee|fees|tuition|meal|meals|food|dining|hostel|accommodat\w*|calendar|schedule|activity|activities|"
    r"event|events|semester|registration|bursar|exam|exams|cost|costs|payment|payments|holiday\s+programme)\b",
    re.I,
)
CONTEXT_WEIGHT = 0.4
MAX_SOURCES = 3


def _apply_variation_notice(user_text: str, reply: "Reply") -> None:
    if reply.intent != ENQUIRY or reply.meta.get("cs_tutor"):
        return
    combined = f"{user_text} {reply.text}"
    if _VARIATION_KEYWORDS.search(combined) and "can change from time to time" not in reply.text.lower() and "subject to change" not in reply.text.lower():
        reply.text = (
            reply.text.rstrip()
            + "\n\n*Note: University activities, fee structures, meal plans, and campus schedules can change from time to time. "
            "Please confirm the latest updates with the Kampala University Bursar, Academic Registrar, or official campus noticeboard.*"
        )


def is_cs_fundamental_query(text: str) -> bool:
    return bool(_CS_KEYWORDS.search(text or ""))


def _is_general_academic_query(text: str) -> bool:
    low = (text or "").lower()
    if any(ku in low for ku in ("kampala university", "ggaba", "luwero", "jinja", "masaka", "mutundwe", "tuition", "bursar")):
        return False
    return is_cs_fundamental_query(text) or bool(_ACADEMIC_GENERAL_KEYWORDS.search(text or ""))


def _search_rag_documents(terms: list, *, user=None, query_text: str = "", limit: int = 3) -> list[dict]:
    """Search active, approved, non-expired indexed PDF/Document chunks."""
    q = (query_text or "").strip() or " ".join(t for t, _ in terms)
    return search_document_chunks(q, user=user, limit=limit)


def _builtin_inline_quiz(topic: str) -> str:
    t = (topic or "Python & Programming Fundamentals").strip()[:90]
    return (
        f"### Quick 3-Question Practice Quiz: {t}\n\n"
        f"**1. In {t}, which practice best prevents runtime or logic bugs?**\n"
        "A. Skipping input validation and edge-case checks\n"
        "B. Breaking the solution into clear inputs, processing steps, and boundary checks\n"
        "C. Copying code without tracing variable values\n"
        "D. Using identical names for unrelated global variables\n\n"
        f"**2. When testing a solution for {t}, what should you verify first?**\n"
        "A. Only the longest possible input\n"
        "B. Normal cases as well as boundary cases (such as 0, empty input, or negative numbers)\n"
        "C. Only whether the file saves without warnings\n"
        "D. Changing the programming language before running\n\n"
        f"**3. Which statement about clean syntax and readability in {t} is true?**\n"
        "A. Descriptive variable names and comments make debugging much faster\n"
        "B. Compilers and interpreters ignore syntax rules when comments are present\n"
        "C. Loops never require a termination condition\n"
        "D. Functions cannot accept parameters or return values\n\n"
        "### Answer Key\n"
        "- **1. B** — Structured decomposition and edge-case validation catch logic errors early.\n"
        "- **2. B** — Testing both typical and boundary inputs ensures reliable behavior.\n"
        "- **3. A** — Clear naming and brief comments make tracing and fixing bugs straightforward."
    )


def _builtin_tutor_fallback(text: str) -> str:
    low = (text or "").lower()
    if _INLINE_QUIZ_RE.search(low):
        return _builtin_inline_quiz(text)
    if "atm" in low:
        return (
            "1. **Plain-Language Concept:** An ATM simulator stores a user's account balance in a variable and uses a `while` loop with `if/elif` menu choices to check balance, deposit funds, or withdraw safely without allowing overdrafts.\n\n"
            "2. **Clean Code Example (Python):**\n"
            "```python\n"
            "balance = 50000  # Starting balance in UGX\n"
            "while True:\n"
            "    print('\\n1. Balance  2. Deposit  3. Withdraw  4. Exit')\n"
            "    choice = input('Choose option: ')\n"
            "    if choice == '1':\n"
            "        print(f'Current Balance: UGX {balance:,}')\n"
            "    elif choice == '2':\n"
            "        amt = int(input('Deposit amount: '))\n"
            "        if amt > 0:\n"
            "            balance += amt\n"
            "    elif choice == '3':\n"
            "        amt = int(input('Withdraw amount: '))\n"
            "        if 0 < amt <= balance:\n"
            "            balance -= amt\n"
            "        else:\n"
            "            print('Insufficient funds or invalid amount.')\n"
            "    elif choice == '4':\n"
            "        break\n"
            "```\n\n"
            "3. **Key Rule / Common Mistake:** Always validate that withdrawal amounts are greater than 0 and less than or equal to `balance` so the account cannot go negative."
        )
    if any(k in low for k in ("difference", "compare", "vs")) and any(k in low for k in ("java", "python", "javascript", "c")):
        return (
            "1. **Plain-Language Concept:** Python uses indentation and dynamic typing for concise scripts, Java uses strict static types and classes (`public static void main`), JavaScript uses `let`/`const` and curly braces for web apps, and C uses explicit types with manual memory control.\n\n"
            "2. **Clean Code Example (Printing a Loop in Python vs Java vs C vs JavaScript):**\n"
            "```python\n# Python (indentation, no semicolons)\nfor i in range(1, 4):\n    print(i)\n```\n"
            "```java\n// Java (strict types + class wrapper)\nfor (int i = 1; i <= 3; i++) {\n    System.out.println(i);\n}\n```\n"
            "```c\n/* C (explicit types + printf) */\nfor (int i = 1; i <= 3; i++) {\n    printf(\"%d\\n\", i);\n}\n```\n\n"
            "3. **Key Rule / Common Mistake:** Never forget semicolons (`;`) and curly braces (`{}`) in Java/C/JS, and never mix tabs with spaces in Python indentation."
        )
    if any(k in low for k in ("area", "triangle", "circle", "circumference", "square")):
        return (
            "1. **Plain-Language Concept:** Geometry programs read dimensions (radius, base, height, or side), apply the mathematical formula (`0.5 * base * height`, `pi * r * r`, `2 * pi * r`, or `side * side`), and display the formatted result.\n\n"
            "2. **Clean Code Example (Python):**\n"
            "```python\n"
            "import math\n\n"
            "def area_triangle(base, height): return 0.5 * base * height\n"
            "def area_circle(r): return math.pi * r * r\n"
            "def circumference_circle(r): return 2 * math.pi * r\n"
            "def area_square(side): return side * side\n\n"
            "print('Triangle:', area_triangle(10, 6))\n"
            "print('Circle Area:', round(area_circle(7), 2))\n"
            "print('Circumference:', round(circumference_circle(7), 2))\n"
            "print('Square:', area_square(5))\n"
            "```\n\n"
            "3. **Key Rule / Common Mistake:** Convert user input with `float(input(...))` instead of leaving it as a string, otherwise multiplication will raise a `TypeError`."
        )
    if "sum of" in low or ("sum" in low and "number" in low):
        return (
            "1. **Plain-Language Concept:** To compute the sum of numbers, initialize an accumulator variable (`total = 0`) and add each number inside a loop.\n\n"
            "2. **Clean Code Example (Python):**\n"
            "```python\n"
            "n = 10\n"
            "total = 0\n"
            "for i in range(1, n + 1):\n"
            "    total += i\n"
            "print('Sum from 1 to', n, '=', total)\n"
            "```\n\n"
            "3. **Key Rule / Common Mistake:** Remember that `range(1, n)` stops at `n - 1`; use `range(1, n + 1)` to include `n`."
        )
    if any(k in low for k in ("oop", "object orient", "class", "classes", "object")):
        return (
            "1. **Plain-Language Concept:** Object-Oriented Programming (OOP) models real-world entities using a **Class** (the blueprint defining attributes and methods) and **Objects** (concrete instances created from that blueprint).\n\n"
            "2. **Clean Code Example (Python Class & Object):**\n"
            "```python\n"
            "class Student:\n"
            "    def __init__(self, name, reg_no):\n"
            "        self.name = name\n"
            "        self.reg_no = reg_no\n\n"
            "    def introduce(self):\n"
            "        return f'{self.name} ({self.reg_no}) - Kampala University'\n\n"
            "s1 = Student('Amina', 'KU/BCS/001')\n"
            "print(s1.introduce())\n"
            "```\n\n"
            "3. **Key Rule / Common Mistake:** In Python classes, always include `self` as the first parameter of instance methods so each object accesses its own attributes."
        )
    if "python" in low:
        return (
            "Here is a clean Python fundamental example:\n\n"
            "```python\n"
            "def is_even(number):\n"
            "    return number % 2 == 0\n\n"
            "for n in range(1, 6):\n"
            "    print(n, 'Even' if is_even(n) else 'Odd')\n"
            "```\n\n"
            "Key idea: break the task into a small function with clear inputs and return values."
        )
    if "sql" in low or "database" in low or "select" in low or "join" in low:
        return (
            "Here is the fundamental SQL pattern:\n\n"
            "```sql\n"
            "SELECT s.student_number, s.full_name, c.course_code\n"
            "FROM students s\n"
            "INNER JOIN enrollments e ON e.student_id = s.id\n"
            "INNER JOIN courses c ON c.id = e.course_id\n"
            "WHERE c.course_code = 'BCS'\n"
            "ORDER BY s.full_name ASC;\n"
            "```\n\n"
            "Key idea: `SELECT` chooses columns, `JOIN` connects primary/foreign keys, `WHERE` filters rows."
        )
    if "java" in low and "javascript" not in low:
        return (
            "Java fundamental example (method + loop):\n\n"
            "```java\n"
            "public class Demo {\n"
            "    public static int sumTo(int n) {\n"
            "        int total = 0;\n"
            "        for (int i = 1; i <= n; i++) total += i;\n"
            "        return total;\n"
            "    }\n"
            "    public static void main(String[] args) {\n"
            "        System.out.println(sumTo(5));\n"
            "    }\n"
            "}\n"
            "```"
        )
    if "javascript" in low or re.search(r"\bjs\b", low):
        return (
            "JavaScript fundamental example:\n\n"
            "```javascript\n"
            "function sumNumbers(items) {\n"
            "  let total = 0;\n"
            "  for (const x of items) total += x;\n"
            "  return total;\n"
            "}\n"
            "console.log(sumNumbers([2, 4, 6])); // 12\n"
            "```"
        )
    if re.search(r"\b(c\+\+|cpp)\b", low) or re.search(r"\bc\s+(language|program|code|pointer|struct)\b", low):
        return (
            "Here is a clean C / C++ example demonstrating functions and pointers:\n\n"
            "```c\n"
            "#include <stdio.h>\n\n"
            "void increment(int *value) {\n"
            "    *value = *value + 1;\n"
            "}\n\n"
            "int main(void) {\n"
            "    int score = 10;\n"
            "    increment(&score);\n"
            "    printf(\"Updated score: %d\\n\", score);\n"
            "    return 0;\n"
            "}\n"
            "```\n\n"
            "- `&score` passes the memory address; `*value` modifies the original variable in place.\n"
            "- Share any compiler error or code snippet if you want me to debug or extend it."
        )
    if "vb" in low or "visual basic" in low:
        return (
            "VB.NET Console fundamental example:\n\n"
            "```vb\n"
            "Module Module1\n"
            "    Sub Main()\n"
            "        For i As Integer = 1 To 5\n"
            "            Console.WriteLine(\"Item \" & i)\n"
            "        Next\n"
            "    End Sub\n"
            "End Module\n"
            "```"
        )
    return (
        "Here is a structured guide for your question:\n"
        "1. Break the problem into Inputs, Processing rules, and Expected Output.\n"
        "2. Check official Kampala University notes or ask a specific question about Python, C/C++, JavaScript, Java, PHP, VB.NET, SQL/Databases, Networks, OS, or KU programmes, fees, and campuses."
    )


def _student_cohort_context(session) -> str:
    """Build cohort context string from the logged-in student's profile when available."""
    user = getattr(session, "user", None)
    if not user or not getattr(user, "is_authenticated", False):
        return ""
    prof = getattr(user, "student_profile", None)
    if not prof:
        return ""
    parts = []
    if prof.institution_type:
        parts.append(f"Institution Level: {prof.institution_type}")
    if prof.university:
        parts.append(f"University: {prof.university}")
    if prof.campus:
        parts.append(f"Campus: {prof.campus}")
    if prof.faculty:
        parts.append(f"Faculty: {prof.faculty}")
    if prof.department:
        parts.append(f"Department: {prof.department}")
    if prof.programme:
        parts.append(f"Programme: {prof.programme}")
    if prof.year_of_study:
        parts.append(f"Year of Study: Year {prof.year_of_study}")
    if not parts:
        return ""
    year_hint = (
        f" When answering timetable or schedule queries, include ONLY Year {prof.year_of_study} entries and omit other study years unless the student explicitly asks about another year or course code."
        if prof.year_of_study
        else " When answering timetable or schedule queries without a specified year, clearly state which year each session belongs to."
    )
    return "Logged-in Student Context (" + "; ".join(parts) + "). Tailor campus/faculty guidance accordingly when relevant." + year_hint


def _builtin_ku_institutional_reply(text: str) -> str | None:
    low = (text or "").lower()
    if any(k in low for k in ("exam mark", "missing mark", "final exam", "exam result", "check mark", "results portal", "exam portal", "retake")):
        return (
            "To check your released examination marks and academic results:\n"
            f"1. Sign in to the official Kampala University Student & Exam Portal: {settings.STUDENT_PORTAL_URL}\n"
            "2. Open your Results / Academic Transcript section to view published course-unit marks.\n"
            "3. If a mark is missing or you need to register for a retake, contact your Faculty Coordinator or the Office of the Academic Registrar with your registration number and exam permit.\n"
            f"4. For additional university notices, visit {settings.UNIVERSITY_WEBSITE_URL}."
        )
    if any(k in low for k in ("kampala university", "founded", "introduced", "director", "board member", "vice chancellor", "kateregga", "about ku", "history of ku")):
        return (
            "**About Kampala University (KU):**\n"
            "- **Founded:** 1999 by Founding Vice Chancellor Owek. Amb. Al-Haj Prof. Badru D. Kateregga, and chartered by Uganda's National Council for Higher Education (NCHE).\n"
            "- **Governance:** Led by the Board of Trustees/Directors, University Council, and University Senate.\n"
            "- **Campuses:** Ggaba (Main Campus), Luwero, Jinja, Masaka, and Mutundwe (School of Nursing & Graduate School).\n"
            f"- **Official Website (latest leadership, contacts & circulars):** {settings.UNIVERSITY_WEBSITE_URL}\n"
            f"- **Student & Exam Portal:** {settings.STUDENT_PORTAL_URL}"
        )
    return None


# ------------------------------------------------------------------ provider selection


def get_provider(cfg: AISettings) -> AIProvider:
    if not cfg.enabled:
        return FallbackProvider()
    name = (cfg.provider or settings.AI_PROVIDER or "").strip().lower()
    if name == "fallback":
        return FallbackProvider()
    if name in ("", "none"):
        if (settings.GEMINI_API_KEY or "").strip():
            name = "gemini"
        elif (settings.OPENAI_API_KEY or "").strip():
            name = "openai"
        else:
            return FallbackProvider()
    if name == "openai":
        return OpenAIProvider(
            settings.OPENAI_API_KEY,
            cfg.model or settings.OPENAI_MODEL or "gpt-4o-mini",
            settings.OPENAI_BASE_URL,
            timeout=settings.AI_TIMEOUT_SECONDS,
            supports_temperature=settings.OPENAI_SUPPORTS_TEMPERATURE,
        )
    if name == "gemini":
        return GeminiProvider(
            settings.GEMINI_API_KEY,
            cfg.model or settings.GEMINI_MODEL or "gemini-2.5-flash",
            settings.GEMINI_BASE_URL,
            timeout=settings.AI_TIMEOUT_SECONDS,
        )
    return FallbackProvider()


# ------------------------------------------------------------------ data


@dataclass
class Reply:
    text: str
    intent: str = ENQUIRY
    band: str = "none"
    score: float | None = None
    grounded: bool = False
    sources: list = field(default_factory=list)
    topic: str = ""
    provider: str = "canned"
    escalation: bool = False
    language: str = ""
    meta: dict = field(default_factory=dict)


@dataclass
class Turn:
    user_message: ChatMessage
    assistant_message: ChatMessage


# ------------------------------------------------------------------ record helpers


def title_of(record) -> str:
    return record.question if hasattr(record, "question") else record.title


def text_of(record) -> str:
    if hasattr(record, "answer"):
        return record.answer
    return f"{record.summary}\n{record.content}" if record.summary else record.content


def source_ref(record, kind: str) -> dict:
    source = record.source if record.source_id else None
    return {
        "kind": kind,
        "public_id": str(record.public_id),
        "slug": getattr(record, "slug", None),
        "title": title_of(record),
        "source_name": source.name if source else "",
        "department": source.department if source else "",
        "verified_date": record.verified_date.isoformat() if record.verified_date else None,
        "category": record.category.slug,
    }


def _attr(value: str) -> str:
    return (value or "").replace('"', "'").replace("<", "(").replace(">", ")")


# ------------------------------------------------------------------ steps


def validate_message(raw) -> str:
    text = injection.clean_user_text(raw if isinstance(raw, str) else "")
    if not text:
        raise ValidationError({"message": ["Message cannot be empty."]})
    if len(text) > settings.CHAT_MAX_MESSAGE_CHARS:
        raise ValidationError({"message": [f"Message is longer than {settings.CHAT_MAX_MESSAGE_CHARS} characters."]})
    return text


def is_followup(text: str, terms: list) -> bool:
    short = len(text.split()) <= 8
    return bool((short and _PRONOUNS.search(text)) or _CONNECTOR.match(text) or not terms)


def _history(session, user_message, turns: int) -> list:
    if turns <= 0:
        return []
    rows = session.messages.filter(superseded=False, id__lt=user_message.id).order_by("-id")[: turns * 2]
    return list(rows)[::-1]


def _log_call(provider, session, *, ok, error_kind="", response=None, started=0.0):
    try:
        AIProviderLog.objects.create(
            provider=provider.name, model=getattr(response, "model", "") or getattr(provider, "model", "") or "",
            ok=ok, error_kind=error_kind,
            latency_ms=getattr(response, "latency_ms", 0) or int((time.monotonic() - started) * 1000),
            prompt_tokens=getattr(response, "prompt_tokens", None),
            completion_tokens=getattr(response, "completion_tokens", None),
            session_public_id=session.public_id,
        )
    except Exception:  # noqa: BLE001 - logging must never break an answer
        logger.exception("Could not write provider log")


def _cache_key(lang, text, chosen, cfg, provider) -> str:
    parts = [lang, normalize_text(text), cfg.prompt_fingerprint, cfg.provider, cfg.model, provider.name,
             cfg.temperature, cfg.max_response_tokens,
             [[kind, str(r.public_id), r.updated_at.isoformat(), r.version] for _, kind, r in chosen]]
    return "kuai:" + hashlib.sha256(json.dumps(parts, default=str).encode()).hexdigest()


# ------------------------------------------------------------------ the pipeline


def _fallback_reply(lang, cfg, **kwargs) -> Reply:
    text = cfg.fallback_message if lang == "en" else canned.FALLBACK_SW
    return Reply(text, band="very_low", escalation=True, language=lang, **kwargs)


def _build_chunk_refs(doc_chunks: list[dict]) -> tuple[list[dict], list[dict]]:
    """Build sanitized AI prompt sources and client citation refs from DocumentChunk hits."""
    context_sources, refs = [], []
    for idx, ch in enumerate(doc_chunks, start=1):
        clean, _ = injection.sanitize_source_text(ch["text"][:3200])
        refs.append(
            {
                "kind": "rag_document",
                "public_id": ch.get("public_id", ""),
                "title": ch["title"],
                "page_number": ch.get("page_number", 1),
                "campus": ch.get("campus", "ALL"),
                "source_name": ch.get("source_name") or f"{ch['title']} (Page {ch.get('page_number', 1)})",
                "department": ch.get("department", "Knowledge Base"),
                "verified_date": ch.get("verified_date") or None,
                "category": ch.get("category") or "rag",
            }
        )
        context_sources.append(
            {
                "id": f"D{idx}",
                "title": _attr(ch["title"]),
                "page_number": ch.get("page_number", 1),
                "campus": _attr(ch.get("campus", "ALL")),
                "department": _attr(ch.get("department", "")),
                "verified": ch.get("verified_date") or "",
                "text": clean,
            }
        )
    return context_sources, refs


_PDF_MARKER_RE = re.compile(r"^\s*(?:\[page\s*\d+\]|\[table\s*\d+\]|page\s*\d+(?:\s*(?:of|/)\s*\d+)?)\s*$", re.I)

_STRONG_SCHEDULE_RE = re.compile(
    r"\b(timetable|time\s*table|schedule|lecture|lectures|exam|exams|examination|venue|venues|"
    r"lecturer|lecturers|taught\s+by|who\s+teaches|teaches|course\s+unit|"
    r"what\s+do\s+we\s+study|what\s+classes|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
    re.I,
)
_DAY_NAMES = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
_DAY_ABBREVS = {
    "mon": "Monday",
    "tue": "Tuesday",
    "tues": "Tuesday",
    "wed": "Wednesday",
    "thu": "Thursday",
    "thur": "Thursday",
    "thurs": "Thursday",
    "fri": "Friday",
    "sat": "Saturday",
    "sun": "Sunday",
}
_TIME_RANGE_RE = re.compile(
    r"\b(\d{1,2}[:.]\d{2}\s*(?:am|pm)?)\s*(?:-|–|—|to)\s*(\d{1,2}[:.]\d{2}\s*(?:am|pm)?)\b",
    re.I,
)
_SINGLE_TIME_RE = re.compile(r"\b(\d{1,2}[:.]\d{2}\s*(?:am|pm))\b", re.I)
_COURSE_CODE_RE = re.compile(r"\b([A-Za-z]{2,6}[-\s]?\d{3,4}(?:\s*/\s*[A-Za-z]{2,6}[-\s]?\d{3,4})*)\b")
_YEAR_PAT_RE = re.compile(r"\b(?:year|yr)\s*([1-8])\b", re.I)
_PROG_CELL_RE = re.compile(
    r"\b(?:BCS|BIT|BBA|BSCS|BSIT|BSSE|LLB|BPA|BCOM|HEC)(?:\s*(?:&|and|/|,)\s*(?:BCS|BIT|BBA|BSCS|BSIT|BSSE|LLB|BPA|BCOM|HEC))*\b",
    re.I,
)
_LECTURER_TITLE_RE = re.compile(r"\b(?:Mr\.?|Mrs\.?|Ms\.?|Dr\.?|Prof\.?|Eng\.?|Rev\.?)\s+[A-Z]", re.M)
_VENUE_CELL_RE = re.compile(
    r"\b(?:lab|room|rm|hall|block|lt|lecture\s*theatre|auditorium|[A-Z]-\d{2,4})\b",
    re.I,
)
_MD_DIVIDER_RE = re.compile(r"^[\s|:\-–—]+$")
_DATE_CELL_RE = re.compile(
    r"\b\d{1,2}\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{4}\b|\b\d{4}-\d{2}-\d{2}\b",
    re.I,
)
_SCHEDULE_FILLER_TERMS = frozenset(
    {
        "timetable", "time", "table", "schedule", "lecture", "lectures", "exam", "exams", "examination",
        "venue", "venues", "room", "hall", "lab", "lecturer", "lecturers", "teach", "teaches", "taught",
        "study", "class", "classes", "course", "unit", "units", "subject", "subjects", "day", "days",
        "when", "where", "who", "year", "yr", "semester", "first", "second", "today", "tomorrow",
        "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
        "mon", "tue", "tues", "wed", "thu", "thur", "thurs", "fri", "sat", "sun",
        "mr", "mrs", "ms", "dr", "prof", "eng", "rev",
    }
)
_SCHEDULE_COL_ALIASES = {
    "day": "day",
    "weekday": "day",
    "date": "date",
    "exam date": "date",
    "time": "time",
    "hours": "time",
    "slot": "time",
    "period": "time",
    "duration": "time",
    "year": "year",
    "study year": "year",
    "academic level": "year",
    "level": "year",
    "programme": "programme",
    "program": "programme",
    "class": "programme",
    "cohort": "programme",
    "group": "programme",
    "course code": "course_code",
    "unit code": "course_code",
    "code": "course_code",
    "paper code": "course_code",
    "course": "subject",
    "course title": "subject",
    "course unit": "subject",
    "subject": "subject",
    "module": "subject",
    "title": "subject",
    "paper": "subject",
    "unit": "subject",
    "venue": "venue",
    "room": "venue",
    "hall": "venue",
    "lab": "venue",
    "location": "venue",
    "lecturer": "lecturer",
    "assigned lecturer": "lecturer",
    "instructor": "lecturer",
    "teacher": "lecturer",
    "facilitator": "lecturer",
    "staff": "lecturer",
    "taught by": "lecturer",
}


def is_schedule_query(text: str) -> bool:
    """Return True when the user is asking about a timetable, lecture, exam, venue, lecturer, or course schedule."""
    raw = (text or "").strip()
    if not raw:
        return False
    if _STRONG_SCHEDULE_RE.search(raw):
        return True
    if classify_query_doc_intent(raw) in ("CIRCULAR", "FEES"):
        return False
    if re.search(r"\bwhen\s+is\b", raw, re.I) and not re.search(r"\bused\b", raw, re.I):
        return True
    if re.search(r"\bwhen\s+does\b", raw, re.I) and (
        re.search(r"\b(?:teach|class|lecture|exam|semester)\b", raw, re.I)
        or not is_cs_fundamental_query(raw)
    ):
        return True
    return False


def _looks_like_schedule_chunk(ch: dict) -> bool:
    if ch.get("doc_type") == "TIMETABLE":
        return True
    blob = f"{ch.get('title', '')} {ch.get('category', '')} {ch.get('heading', '')}".lower()
    if any(k in blob for k in ("timetable", "schedule", "exam", "lecture")):
        return True
    txt = (ch.get("text") or "").lower()
    return ("schedule entry" in txt) or ("|" in txt and any(d in txt for d in _DAY_NAMES))


def _normalize_day_token(val: str) -> str:
    low = (val or "").strip().lower()
    for d in _DAY_NAMES:
        if re.search(rf"\b{d}\b", low):
            return d.capitalize()
    for ab, full in _DAY_ABBREVS.items():
        if re.search(rf"\b{ab}\b", low):
            return full
    return (val or "").strip()


def _extract_heading_schedule_context(line: str, current_ctx: dict) -> dict:
    ctx = dict(current_ctx)
    yr_m = _YEAR_PAT_RE.search(line or "")
    if yr_m:
        ctx["year"] = f"Year {yr_m.group(1)}"
    prog_m = _PROG_CELL_RE.search(line or "")
    if prog_m and "|" not in (line or ""):
        ctx["programme"] = prog_m.group(0).strip()
    for d in _DAY_NAMES:
        if re.search(rf"\b{d}\b", (line or "").lower()) and "|" not in (line or ""):
            ctx["day"] = d.capitalize()
            break
    return ctx


def _assign_cell_value(entry: dict, col_key: str, val: str) -> None:
    v = (val or "").strip()
    if not v or v in ("-", "—", "N/A", "n/a"):
        return
    if col_key == "day":
        entry["day"] = _normalize_day_token(v)
    elif col_key == "year":
        ym = _YEAR_PAT_RE.search(v)
        entry["year"] = f"Year {ym.group(1)}" if ym else (f"Year {v}" if v.isdigit() else v)
    elif col_key == "programme":
        ym = _YEAR_PAT_RE.search(v)
        if ym and not entry.get("year"):
            entry["year"] = f"Year {ym.group(1)}"
            rem = _YEAR_PAT_RE.sub("", v).strip(" -/,:")
            entry["programme"] = rem
        else:
            entry["programme"] = v
    elif col_key in entry and not entry[col_key]:
        entry[col_key] = v
    elif col_key == "subject" and entry.get("subject") and v not in entry["subject"]:
        entry["subject"] = f"{entry['subject']} — {v}"


def _classify_plain_cells(cells: list[str], entry: dict) -> None:
    leftovers: list[str] = []
    for cell in cells:
        c = cell.strip()
        if not c or c in ("-", "—"):
            continue
        low = c.lower()
        if not entry["day"] and any(re.search(rf"\b{d}\b", low) for d in (*_DAY_NAMES, *_DAY_ABBREVS)):
            entry["day"] = _normalize_day_token(c)
            continue
        if not entry["date"] and _DATE_CELL_RE.search(c):
            entry["date"] = c
            continue
        if not entry["time"] and (_TIME_RANGE_RE.search(c) or _SINGLE_TIME_RE.search(c)):
            entry["time"] = c
            continue
        if not entry["lecturer"] and _LECTURER_TITLE_RE.search(c):
            entry["lecturer"] = c
            continue
        if not entry["year"] and _YEAR_PAT_RE.search(c) and len(c) <= 28:
            _assign_cell_value(entry, "programme" if _PROG_CELL_RE.search(c) else "year", c)
            continue
        if not entry["programme"] and _PROG_CELL_RE.fullmatch(c):
            entry["programme"] = c
            continue
        if not entry["course_code"] and _COURSE_CODE_RE.fullmatch(c):
            entry["course_code"] = c
            continue
        if not entry["venue"] and _VENUE_CELL_RE.search(c) and not _COURSE_CODE_RE.search(c):
            entry["venue"] = c
            continue
        leftovers.append(c)

    for c in leftovers:
        if not entry["subject"]:
            # Extract leading course code if packed together like "CSC 1101 - Introduction to Python"
            cm = re.match(
                r"^([A-Za-z]{2,6}[-\s]?\d{3,4}(?:\s*/\s*[A-Za-z]{2,6}[-\s]?\d{3,4})*)\s*[-–:]\s*(.+)$",
                c,
            )
            if cm and not entry["course_code"]:
                entry["course_code"] = cm.group(1).strip()
                entry["subject"] = cm.group(2).strip()
            else:
                entry["subject"] = c
        elif not entry["venue"]:
            entry["venue"] = c
        elif not entry["lecturer"]:
            entry["lecturer"] = c


def _looks_like_table_header(cells: list[str]) -> list[str] | None:
    if len(cells) < 2:
        return None
    mapped: list[str] = []
    hits = 0
    for c in cells:
        k = re.sub(r"\s+", " ", c.strip().lower().rstrip(":"))
        alias = _SCHEDULE_COL_ALIASES.get(k, "")
        mapped.append(alias)
        if alias:
            hits += 1
    if hits >= 2 and hits >= len(cells) // 2:
        return mapped
    return None


def _parse_pipe_row(line: str, header_cols: list[str] | None = None, ctx: dict | None = None) -> dict | None:
    raw = (line or "").strip()
    if "|" not in raw or _MD_DIVIDER_RE.match(raw):
        return None
    trimmed = raw.strip("|").strip()
    cells = [c.strip() for c in trimmed.split("|")]
    cells = [c for c in cells if c != ""]
    if len(cells) < 2:
        return None

    # Check if this row is itself a table header (e.g., "Day | Time | Course | Venue | Lecturer")
    if _looks_like_table_header(cells) is not None:
        return None

    entry = {
        "day": "",
        "date": "",
        "time": "",
        "year": "",
        "programme": "",
        "course_code": "",
        "subject": "",
        "venue": "",
        "lecturer": "",
    }

    kv_pairs = []
    for cell in cells:
        if ":" in cell:
            k_raw, v_raw = cell.split(":", 1)
            k_norm = re.sub(r"\s+", " ", k_raw.strip().lower())
            if k_norm in _SCHEDULE_COL_ALIASES:
                kv_pairs.append((_SCHEDULE_COL_ALIASES[k_norm], v_raw.strip()))
    if kv_pairs and len(kv_pairs) >= max(2, len(cells) // 2):
        for col_key, val in kv_pairs:
            _assign_cell_value(entry, col_key, val)
    elif header_cols and len(header_cols) == len(cells):
        for col_key, val in zip(header_cols, cells):
            if col_key:
                _assign_cell_value(entry, col_key, val)
            else:
                _classify_plain_cells([val], entry)
    else:
        _classify_plain_cells(cells, entry)

    if ctx:
        if not entry["year"] and ctx.get("year"):
            entry["year"] = ctx["year"]
        if not entry["day"] and ctx.get("day"):
            entry["day"] = ctx["day"]
        if not entry["programme"] and ctx.get("programme"):
            entry["programme"] = ctx["programme"]

    filled = sum(1 for v in entry.values() if v)
    if filled < 2 or not (entry["subject"] or entry["course_code"] or entry["lecturer"] or entry["day"] or entry["date"]):
        return None
    return entry


def _format_time_phrase(raw_time: str) -> str:
    t = re.sub(r"\s+", " ", (raw_time or "").strip())
    if not t:
        return ""
    m = _TIME_RANGE_RE.search(t)
    if m:
        return f"from {m.group(1).strip()} to {m.group(2).strip()}"
    if t.lower().startswith(("from ", "at ", "between ")):
        return t[0].lower() + t[1:]
    return f"at {t}"


def _format_cohort_phrase(year: str, programme: str) -> str:
    y = (year or "").strip()
    p = (programme or "").strip()
    if p and "/" in p:
        p = " and ".join(seg.strip() for seg in p.split("/") if seg.strip())
    if y and p and y.lower() not in p.lower():
        return f"{y} {p} students"
    if p:
        return f"{p} students" if "student" not in p.lower() else p
    if y:
        return f"{y} students"
    return ""


def _format_course_phrase(course_code: str, subject: str) -> str:
    code = (course_code or "").strip()
    subj = (subject or "").strip()
    if subj and code:
        if normalize_text(code) in normalize_text(subj):
            return subj
        return f"{subj} ({code})"
    return subj or code


def _format_when_slot(day: str, date_str: str, raw_time: str) -> str:
    parts = []
    if day:
        parts.append(f"on {day}")
    elif date_str:
        parts.append(f"on {date_str}")
    if date_str and day and date_str.lower() not in day.lower():
        parts.append(f"({date_str})")
    tp = _format_time_phrase(raw_time)
    if tp:
        parts.append(tp)
    return " ".join(parts).strip()


def _detect_answer_focus(query_text: str) -> str:
    low = (query_text or "").lower()
    if any(k in low for k in ("who teaches", "when does", "lecturer", "taught by", "teach")):
        if not any(d in low for d in _DAY_NAMES):
            return "lecturer"
    if _COURSE_CODE_RE.search(query_text or "") or re.search(r"\bwhen\s+is\b", low):
        if not any(d in low for d in _DAY_NAMES):
            return "course"
    return "day"


def _join_natural_list(items: list[str]) -> str:
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return ", ".join(items[:-1]) + f", and {items[-1]}"


def _format_schedule_sentence(entry: dict, *, focus: str = "day") -> str:
    slots = entry.get("slots") or [(entry.get("day", ""), entry.get("date", ""), entry.get("time", ""))]
    slot_phrases = [s for s in (_format_when_slot(d, dt, tm) for d, dt, tm in slots) if s]
    when_phrase = _join_natural_list(slot_phrases)
    cohort = _format_cohort_phrase(entry.get("year", ""), entry.get("programme", ""))
    course = _format_course_phrase(entry.get("course_code", ""), entry.get("subject", ""))
    venue = (entry.get("venue") or "").strip()
    lecturer = (entry.get("lecturer") or "").strip()

    venue_phrase = f"in {venue}" if venue and not venue.lower().startswith(("in ", "at ")) else venue
    taught_phrase = f", taught by {lecturer}" if lecturer else ""

    if focus == "lecturer" and lecturer:
        parts = [f"{lecturer} teaches {course or 'this course'}"]
        if cohort:
            parts.append(f"for {cohort}")
        if when_phrase:
            parts.append(when_phrase)
        if venue_phrase:
            parts.append(venue_phrase)
        return " ".join(parts).rstrip(".") + "."

    if focus == "course" or (not slots[0][0] and slots[0][1]):
        parts = [course or "This session"]
        if cohort:
            parts.append(f"for {cohort}")
        parts.append("is scheduled" if (slots[0][1] or "exam" in course.lower()) else "is held")
        if when_phrase:
            parts.append(when_phrase)
        if venue_phrase:
            parts.append(venue_phrase)
        sentence = " ".join(parts)
        if taught_phrase:
            sentence += taught_phrase
        return sentence.rstrip(".") + "."

    # Default day-first conversational statement
    lead = when_phrase[0].upper() + when_phrase[1:] if when_phrase else ""
    if lead and cohort:
        core = f"{lead}, {cohort} have {course or 'a scheduled session'}"
    elif lead:
        core = f"{lead}, {course or 'a scheduled session'} takes place"
    elif cohort:
        core = f"{cohort} have {course or 'a scheduled session'}"
    else:
        core = course or "Scheduled session"

    if venue_phrase:
        core = f"{core} {venue_phrase}"
    if taught_phrase:
        core = f"{core}{taught_phrase}"
    return core.rstrip(".") + "."


def _group_schedule_entries(entries: list[dict], focus: str) -> list[dict]:
    if focus not in ("lecturer", "course") or len(entries) <= 1:
        return entries
    grouped: list[dict] = []
    by_key: dict[tuple, dict] = {}
    for e in entries:
        key = (
            e.get("lecturer", "").lower(),
            e.get("course_code", "").lower(),
            e.get("subject", "").lower(),
            e.get("year", "").lower(),
            e.get("programme", "").lower(),
            e.get("venue", "").lower(),
        )
        slot = (e.get("day", ""), e.get("date", ""), e.get("time", ""))
        if key in by_key:
            if slot not in by_key[key]["slots"]:
                by_key[key]["slots"].append(slot)
        else:
            item = dict(e)
            item["slots"] = [slot]
            by_key[key] = item
            grouped.append(item)
    return grouped


def _entry_blob(entry: dict) -> str:
    return normalize_text(
        " ".join(
            [
                entry.get("day", ""),
                entry.get("date", ""),
                entry.get("time", ""),
                entry.get("year", ""),
                entry.get("programme", ""),
                entry.get("course_code", ""),
                entry.get("subject", ""),
                entry.get("venue", ""),
                entry.get("lecturer", ""),
            ]
        )
    )


def _filter_schedule_entries(entries: list[dict], query_text: str, *, user=None) -> tuple[list[dict], dict]:
    """Filter parsed timetable entries strictly by day, code, lecturer, subject, and student year."""
    low = (query_text or "").lower()

    target_days: set[str] = {d.capitalize() for d in _DAY_NAMES if re.search(rf"\b{d}\b", low)}
    for ab, full in _DAY_ABBREVS.items():
        if re.search(rf"\b{ab}\b", low):
            target_days.add(full)

    code_tokens = [
        re.sub(r"[\s-]+", "", c.lower())
        for c in re.findall(r"\b[A-Za-z]{2,6}[-\s]?\d{3,4}\b", query_text or "")
    ]
    explicit_year_m = _YEAR_PAT_RE.search(query_text or "")
    explicit_year = explicit_year_m.group(1) if explicit_year_m else ""

    user_year = ""
    if user and getattr(user, "is_authenticated", False):
        prof = getattr(user, "student_profile", None)
        if prof and getattr(prof, "year_of_study", None):
            user_year = str(prof.year_of_study)

    sig_words = [
        w for w in grounding.significant_terms(query_text)
        if w not in _SCHEDULE_FILLER_TERMS and len(w) >= 3
    ]

    filtered = list(entries)
    filter_info = {"target_days": sorted(target_days), "filtered_out_all": False}

    if target_days:
        day_hits = [e for e in filtered if e.get("day") in target_days or any(d.lower() in e.get("date", "").lower() for d in target_days)]
        if not day_hits:
            return [], {**filter_info, "filtered_out_all": True, "reason": "day"}
        filtered = day_hits

    if code_tokens:
        code_hits = [
            e for e in filtered
            if any(
                ct in re.sub(r"[\s-]+", "", f"{e.get('course_code', '')} {e.get('subject', '')}".lower())
                for ct in code_tokens
            )
        ]
        if code_hits:
            filtered = code_hits

    lecturer_intent = bool(
        re.search(r"\b(?:when\s+does|lecturer|teach|teaches|taught\s+by)\b", low)
        or _LECTURER_TITLE_RE.search(query_text or "")
    )
    if sig_words:
        if lecturer_intent:
            lec_hits = [
                e for e in filtered
                if e.get("lecturer") and any(w in normalize_text(e["lecturer"]) for w in sig_words)
            ]
            if lec_hits:
                filtered = lec_hits
                sig_words = [w for w in sig_words if not any(w in normalize_text(e["lecturer"]) for e in lec_hits)]

        if sig_words:
            subj_hits = [e for e in filtered if any(w in _entry_blob(e) for w in sig_words)]
            if subj_hits:
                filtered = subj_hits

    wanted_year = explicit_year or user_year
    if wanted_year and filtered:
        year_hits = [e for e in filtered if re.search(rf"\b{re.escape(wanted_year)}\b", e.get("year", ""))]
        if year_hits:
            filtered = year_hits
        elif explicit_year:
            return [], {**filter_info, "filtered_out_all": True, "reason": "year", "wanted_year": explicit_year}

    return filtered, filter_info


_SCHEDULE_SENTENCE_RE = re.compile(
    r"^Schedule\s+Entry(?:\s*\(([^)]+)\))?\s*:\s*On\s+(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\s+"
    r"from\s+(.+?),\s+(.+?)(?:\s+takes\s+place\s+at\s+Venue:\s*(.+?))?"
    r"(?:(?:,\s*taught\s+by|\s+is\s+taught\s+by)\s+Lecturer:\s*(.+?))?\.?$",
    re.I,
)


def _parse_schedule_sentence(line: str, ctx: dict | None = None) -> dict | None:
    """Parse pre-bound 'Schedule Entry (...): On Day from Time, ...' lines produced by document_parser."""
    m = _SCHEDULE_SENTENCE_RE.match((line or "").strip())
    if not m:
        return None
    sec_label, day_str, time_str, course_raw, venue_raw, lecturer_raw = m.groups()
    course_raw = (course_raw or "").strip()
    course_code = ""
    subject = course_raw
    cm = re.match(
        r"^([A-Za-z]{2,6}[-\s]?\d{3,4}(?:\s*/\s*[A-Za-z]{2,6}[-\s]?\d{3,4})*)\s*[—–\-:]+\s*(.+)$",
        course_raw,
    )
    if cm:
        course_code = cm.group(1).strip()
        subject = cm.group(2).strip()
    elif _COURSE_CODE_RE.search(course_raw):
        first_code = _COURSE_CODE_RE.search(course_raw)
        if first_code:
            course_code = first_code.group(1).strip()

    year_val = (sec_label or "").strip() or (ctx.get("year", "") if ctx else "")
    return {
        "day": day_str.capitalize(),
        "date": "",
        "time": (time_str or "").strip(),
        "year": year_val,
        "programme": (ctx.get("programme", "") if ctx else ""),
        "course_code": course_code,
        "subject": subject,
        "venue": (venue_raw or "").strip(),
        "lecturer": (lecturer_raw or "").strip(),
    }


def _extract_schedule_entries_from_chunks(doc_chunks: list[dict]) -> list[dict]:
    entries: list[dict] = []
    seen_rows: set[str] = set()
    for ch in doc_chunks:
        ctx = _extract_heading_schedule_context(f"{ch.get('title', '')} {ch.get('heading', '')}", {})
        header_cols: list[str] | None = None
        for raw_ln in (ch.get("text") or "").splitlines():
            ln = raw_ln.strip()
            if not ln or _PDF_MARKER_RE.match(ln):
                continue
            sent_parsed = _parse_schedule_sentence(ln, ctx=ctx)
            if sent_parsed:
                key = _entry_blob(sent_parsed)
                if key and key not in seen_rows:
                    seen_rows.add(key)
                    entries.append(sent_parsed)
                continue
            if "|" not in ln:
                ctx = _extract_heading_schedule_context(ln, ctx)
                header_cols = None
                continue
            if _MD_DIVIDER_RE.match(ln):
                continue
            cells = [c.strip() for c in ln.strip("|").split("|") if c.strip()]
            maybe_header = _looks_like_table_header(cells)
            if maybe_header is not None:
                header_cols = maybe_header
                continue
            parsed = _parse_pipe_row(ln, header_cols=header_cols, ctx=ctx)
            if parsed:
                key = _entry_blob(parsed)
                if key and key not in seen_rows:
                    seen_rows.add(key)
                    entries.append(parsed)
    return entries


_ABBREV_DOT_TOKEN = "\x00DOT\x00"
_ABBREV_WORD_RE = re.compile(
    r"\b(Mr|Mrs|Ms|Dr|Prof|Eng|Rev|Hon|Amb|Owek|Al-Haj|Sr|Jr|St|No|Sem|Dept|Fig|Vol|vs|etc|e\.g|i\.e)\.",
    re.I,
)
_INITIAL_DOT_RE = re.compile(r"(?<![A-Za-z])([A-Z])\.(?=\s+[A-Z])")


def _split_sentences_safe(text: str) -> list[str]:
    """Split prose on sentence boundaries without breaking on titles/abbreviations (Ms., Dr., e.g., etc.)."""
    raw = (text or "").strip()
    if not raw:
        return []
    safe = _ABBREV_WORD_RE.sub(lambda m: m.group(1) + _ABBREV_DOT_TOKEN, raw)
    safe = _INITIAL_DOT_RE.sub(lambda m: m.group(1) + _ABBREV_DOT_TOKEN, safe)
    safe = safe.replace("e.g.", f"e{_ABBREV_DOT_TOKEN}g{_ABBREV_DOT_TOKEN}")
    safe = safe.replace("i.e.", f"i{_ABBREV_DOT_TOKEN}e{_ABBREV_DOT_TOKEN}")
    parts = [s.replace(_ABBREV_DOT_TOKEN, ".").strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9(\"'`])", safe)]
    return [p for p in parts if p]


def _ensure_single_source_line(text: str, title: str) -> str:
    """Remove duplicate Source: lines and ensure one clean Source: <title> footer at the bottom."""
    clean_title = (title or "Kampala University Document").strip()
    kept_lines = [
        ln for ln in (text or "").splitlines()
        if not re.match(r"^\s*(?:\*\*)?\s*source\s*:", ln, re.I)
    ]
    body = "\n".join(kept_lines).strip()
    return f"{body}\n\nSource: {clean_title}" if body else f"Source: {clean_title}"


def convert_schedule_tables_to_prose(answer_text: str, query_text: str = "", *, user=None) -> str:
    """Guardrail: replace any Markdown tables or raw pipe-delimited schedule rows with natural prose sentences."""
    if not answer_text or "|" not in answer_text:
        return answer_text

    lines = answer_text.splitlines()
    out_lines: list[str] = []
    i = 0
    focus = _detect_answer_focus(query_text)

    while i < len(lines):
        if "|" not in lines[i]:
            out_lines.append(lines[i])
            i += 1
            continue

        # Collect contiguous pipe block
        block: list[str] = []
        while i < len(lines) and "|" in lines[i]:
            block.append(lines[i])
            i += 1

        parsed_rows: list[dict] = []
        header_cols: list[str] | None = None
        fallback_prose: list[str] = []
        for bl in block:
            stripped = bl.strip()
            if _MD_DIVIDER_RE.match(stripped):
                continue
            cells = [c.strip() for c in stripped.strip("|").split("|") if c.strip()]
            maybe_hdr = _looks_like_table_header(cells)
            if maybe_hdr is not None:
                header_cols = maybe_hdr
                continue
            parsed = _parse_pipe_row(stripped, header_cols=header_cols)
            if parsed:
                parsed_rows.append(parsed)
            elif len(cells) >= 2:
                # Strip raw pipes even if not recognized as a full schedule row
                cleaned_cells = [re.sub(r"^[A-Za-z ]+:\s*", "", c).strip() for c in cells]
                fallback_prose.append(f"- {', '.join(c for c in cleaned_cells if c)}")

        if parsed_rows:
            if query_text and len(parsed_rows) > 1:
                narrowed, _ = _filter_schedule_entries(parsed_rows, query_text, user=user)
                if narrowed:
                    parsed_rows = narrowed
            grouped = _group_schedule_entries(parsed_rows, focus)
            if len(grouped) == 1:
                out_lines.append(_format_schedule_sentence(grouped[0], focus=focus))
            else:
                for row in grouped:
                    out_lines.append(f"- {_format_schedule_sentence(row, focus=focus)}")
        else:
            out_lines.extend(fallback_prose)

    return re.sub(r"\n{3,}", "\n\n", "\n".join(out_lines)).strip()


def synthesize_focused_pdf_reply(query_text: str, doc_chunks: list[dict], *, user=None) -> str:
    """Synthesize a clean, focused reply from relevant PDF/DOCX chunks without raw dumps or broken abbreviations."""
    top_doc = doc_chunks[0]
    top_doc_id = top_doc.get("document_id")
    same_doc_chunks = [c for c in doc_chunks if c.get("document_id") == top_doc_id] or [top_doc]

    has_non_schedule_intent = bool(
        re.search(
            r"\b(tuition|fee|fees|ugx|cost|bursar|payment|hostel|scholarship|requirement|clearance)\b",
            query_text or "",
            re.I,
        )
    )
    schedule_mode = (
        not has_non_schedule_intent
        and (is_schedule_query(query_text) or any(_looks_like_schedule_chunk(c) for c in same_doc_chunks))
    )
    if schedule_mode:
        all_entries = _extract_schedule_entries_from_chunks(same_doc_chunks)
        if all_entries:
            matched, info = _filter_schedule_entries(all_entries, query_text, user=user)
            if not matched and info.get("filtered_out_all"):
                if info.get("reason") == "day" and info.get("target_days"):
                    days_str = _join_natural_list(info["target_days"])
                    return (
                        f"I did not find any sessions scheduled for {days_str} in {top_doc['title']}.\n\n"
                        f"Source: {top_doc['title']}"
                    )
                if info.get("reason") == "year" and info.get("wanted_year"):
                    return (
                        f"I did not find Year {info['wanted_year']} timetable entries matching your query in {top_doc['title']}.\n\n"
                        f"Source: {top_doc['title']}"
                    )
            chosen_entries = matched or all_entries[:4]
            focus = _detect_answer_focus(query_text)
            grouped = _group_schedule_entries(chosen_entries, focus)
            sentences = [_format_schedule_sentence(entry, focus=focus) for entry in grouped[:8]]
            if len(sentences) == 1:
                s0 = sentences[0]
                if re.match(r"^(?:On|From|In|For|The|This)\s+", s0):
                    s0 = s0[0].lower() + s0[1:]
                body = f"According to {top_doc['title']}, {s0}"
            else:
                body = "\n".join(f"- {s}" for s in sentences)
            return _ensure_single_source_line(body, top_doc["title"])

    sig_terms = grounding.significant_terms(query_text)
    code_tokens = [c.lower() for c in re.findall(r"\b[a-zA-Z]{2,6}[-\s]?\d{2,4}(?:-\d+)?\b", query_text)]

    candidate_lines: list[tuple[float, set[str], bool, str]] = []
    seen_norm: set[str] = set()
    for chunk_rank, ch in enumerate(same_doc_chunks[:4]):
        heading = (ch.get("heading") or "").strip()
        heading_low = normalize_text(heading)
        for raw_ln in (ch.get("text") or "").splitlines():
            ln = raw_ln.strip()
            if not ln or _PDF_MARKER_RE.match(ln):
                continue
            # Preserve pipe-delimited rows and sentence abbreviations (Ms., Dr., e.g.) cleanly
            units = [ln] if "|" in ln else _split_sentences_safe(ln)
            for unit in units:
                if _PDF_MARKER_RE.match(unit):
                    continue
                unit_low = normalize_text(unit)
                if not unit_low or unit_low in seen_norm:
                    continue
                is_heading_line = bool(heading_low and unit_low == heading_low and "|" not in unit)
                is_banner = is_heading_line or (
                    len(unit.split()) <= 10 and "|" not in unit and not re.search(r"[.:!?;\d]", unit)
                )
                matched_terms = {
                    t
                    for t in sig_terms
                    if len(t) >= 2 and (t in unit_low or grounding.stem(t) in unit_low)
                }
                hits = len(matched_terms)
                code_hits = sum(2 for code in code_tokens if code in unit.lower())
                score = hits + code_hits - (chunk_rank * 0.25)
                if is_heading_line and hits == 0 and code_hits == 0:
                    continue
                if score > 0:
                    seen_norm.add(unit_low)
                    candidate_lines.append((score, matched_terms, is_banner, unit))

    if not candidate_lines:
        for raw_ln in (top_doc.get("text") or "").splitlines():
            ln = raw_ln.strip()
            if not ln or _PDF_MARKER_RE.match(ln):
                continue
            ln_low = normalize_text(ln)
            if ln_low and ln_low not in seen_norm:
                seen_norm.add(ln_low)
                candidate_lines.append((0.1, set(), False, ln))
            if len(candidate_lines) >= 4:
                break

    candidate_lines.sort(key=lambda item: (item[0], not item[2], len(item[1])), reverse=True)
    best_term_count = max((len(m) for _, m, _, _ in candidate_lines), default=0)
    covered_terms: set[str] = set()
    chosen_lines: list[str] = []
    for _, m_terms, is_banner, line in candidate_lines:
        if best_term_count >= 2 and len(m_terms) < best_term_count and not (m_terms - covered_terms):
            continue
        chosen_lines.append(line)
        if not is_banner:
            covered_terms.update(m_terms)
        if len(chosen_lines) >= 6:
            break
    formatted_lines = []
    total_chars = 0
    for line in chosen_lines:
        clean_line = line.lstrip("-*• ").strip()
        if "|" in clean_line:
            clean_line = ", ".join(seg.strip() for seg in clean_line.split("|") if seg.strip())
        if len(chosen_lines) == 1:
            formatted_lines.append(clean_line)
            break
        bullet = f"- {clean_line}"
        if total_chars + len(bullet) > 850 and formatted_lines:
            break
        formatted_lines.append(bullet)
        total_chars += len(bullet)

    body = "\n".join(formatted_lines) if formatted_lines else extract_text(top_doc.get("text", ""), limit=500)
    return _ensure_single_source_line(body, top_doc["title"])


def _answer_from_doc_chunks(session, user_message, text, lang, cfg, history, doc_chunks, faq_chosen=None) -> Reply:
    """Answer directly from top digested Knowledge Base PDF/DOCX chunks (with optional strong FAQ context)."""
    top_doc = doc_chunks[0]
    top_score = float(top_doc.get("score") or 0.75)
    schedule_query = is_schedule_query(text) or any(_looks_like_schedule_chunk(c) for c in doc_chunks[:3])
    meta = {"rag_doc": True, "retrieved": len(doc_chunks)}
    user_obj = getattr(session, "user", None)

    context_sources, refs = _build_chunk_refs(doc_chunks[:6])
    if faq_chosen:
        for idx, (_, kind, record) in enumerate(faq_chosen[:1], start=len(context_sources) + 1):
            clean, _ = injection.sanitize_source_text(text_of(record)[:2500])
            ref = source_ref(record, kind)
            refs.append(ref)
            context_sources.append(
                {
                    "id": f"S{idx}",
                    "title": _attr(title_of(record)),
                    "department": _attr(ref["department"]),
                    "verified": ref["verified_date"] or "",
                    "text": clean,
                }
            )

    provider = get_provider(cfg)
    if not isinstance(provider, FallbackProvider):
        system_prompt = (
            (cfg.system_prompt or DEFAULT_SYSTEM_PROMPT)
            + "\n\nSYNTHESIS & FOCUS RULES:\n"
            + "- Answer ONLY the specific question or topic asked by the user; strictly ignore unrelated neighboring sections or topics.\n"
            + "- Synthesize a warm, confident, student-friendly response in clear natural prose (like a helpful university advisor).\n"
            + "- NEVER dump raw bullet lists from PDF pages, page headers, footers, or 'Schedule Entry' labels.\n"
            + f"- End with exactly ONE compact reference line: Source: {top_doc['title']}"
        )
        if schedule_query:
            system_prompt = f"{system_prompt}\n\n{TIMETABLE_PROSE_RULES}"
        cohort_ctx = _student_cohort_context(session)
        if cohort_ctx:
            system_prompt = f"{system_prompt}\n\n{cohort_ctx}"
        messages = [
            {"role": "user" if m.sender == ChatMessage.Sender.USER else "assistant", "content": m.content[:2000]}
            for m in history
        ] + [{"role": "user", "content": text}]
        started = time.monotonic()
        try:
            resp = provider.generate_response(
                messages,
                {
                    "system_prompt": system_prompt,
                    "sources": context_sources,
                    "language": lang,
                    "temperature": cfg.temperature,
                    "max_tokens": cfg.max_response_tokens,
                },
            )
            _log_call(provider, session, ok=True, response=resp, started=started)
            allowed_blobs = [s["text"] for s in context_sources] + [
                f"{s['title']} Page {s.get('page_number', '')} 1999 https://www.ku.ac.ug https://eportal.ku.ac.ug"
                for s in context_sources
            ]
            is_educational_doc = (
                top_doc.get("doc_type") == "NOTES"
                or top_doc.get("category") in ("lecture notes", "notes", "tutorial")
                or (
                    is_cs_fundamental_query(text)
                    and not any(k in text.lower() for k in ("fee", "tuition", "bank", "bursar", "timetable", "exam", "circular", "graduation"))
                    and not schedule_query
                )
            )
            allowed_blob_str = " ".join([*allowed_blobs, text])
            if is_educational_doc:
                grounding_ok = (
                    not (grounding._emails(resp.text) - grounding._emails(allowed_blob_str))
                    and not (grounding._links(resp.text) - grounding._links(allowed_blob_str))
                )
            else:
                chk = grounding.check_answer(resp.text, allowed_blobs, text)
                grounding_ok = chk.ok
                if not grounding_ok:
                    logger.warning("RAG doc LLM answer failed grounding check: %s", chk.unsupported)

            if injection.output_is_safe(resp.text, system_prompt, allowed_texts=allowed_blobs) and grounding_ok:
                ans = resp.text.strip()
                if schedule_query or "|" in ans:
                    ans = convert_schedule_tables_to_prose(ans, text, user=user_obj)
                ans = _ensure_single_source_line(ans, top_doc["title"])
                return Reply(
                    ans,
                    intent=ENQUIRY,
                    band="high",
                    score=top_score,
                    grounded=True,
                    sources=refs,
                    topic=top_doc["title"][:200],
                    provider=provider.name,
                    language=lang,
                    meta=meta,
                )
        except ProviderError as exc:
            logger.warning("RAG doc LLM provider error (%s); falling back to local synthesis", exc.kind)
            _log_call(provider, session, ok=False, error_kind=exc.kind, started=started)

    fallback_body = synthesize_focused_pdf_reply(text, doc_chunks, user=user_obj)
    return Reply(
        fallback_body,
        intent=ENQUIRY,
        band="high",
        score=top_score,
        grounded=True,
        sources=refs,
        topic=top_doc["title"][:200],
        provider="fallback",
        language=lang,
        meta=meta,
    )


def _answer_enquiry(session, user_message, text, lang, cfg, use_cache, *, pre_chunks=None) -> Reply:
    history = _history(session, user_message, cfg.history_turns)
    current = grounding.significant_terms(text)
    followup = is_followup(text, current)
    topic_terms = []
    if followup:
        previous = next((m for m in reversed(history) if m.sender == ChatMessage.Sender.ASSISTANT
                         and m.grounded and m.topic), None)
        if previous is None:
            return Reply(canned.CLARIFY[lang], language=lang, meta={"followup": True, "needs_context": True})
        topic_terms = [t for t in grounding.significant_terms(previous.topic) if t not in current]
    terms = [(t, 1.0) for t in current] + [(t, CONTEXT_WEIGHT) for t in topic_terms]
    if not terms:
        return Reply(canned.CLARIFY[lang], language=lang, meta={"followup": True, "needs_context": True})

    query = " ".join(t for t, _ in terms)
    user_obj = getattr(session, "user", None)
    chunk_limit = 6 if is_schedule_query(text) else 4
    doc_chunks = pre_chunks if pre_chunks is not None else search_document_chunks(
        f"{text} {query}".strip(), user=user_obj, limit=chunk_limit
    )
    hits, used_language = search_public(query, language=lang, limit=4), lang
    if not hits and lang != "en":
        hits = search_public(query, language="en", limit=4)
        used_language = "en" if hits else lang
    if not hits:
        if doc_chunks:
            return _answer_from_doc_chunks(session, user_message, text, lang, cfg, history, doc_chunks)
        ku_fact = _builtin_ku_institutional_reply(text)
        if ku_fact:
            return Reply(
                ku_fact,
                intent=ENQUIRY,
                band="high",
                score=0.85,
                grounded=True,
                topic="Kampala University Info",
                provider="fallback",
                language=lang,
                meta={"retrieved": 0},
            )
        if _is_general_academic_query(text):
            return _answer_cs_tutor(session, user_message, text, lang, cfg)
        return _fallback_reply(lang, cfg, meta={"retrieved": 0})

    wanted = normalize_text(text)
    scored = sorted(
        ((grounding.support_score(terms, title_of(h.record), text_of(h.record),
                                  getattr(h.record, "keywords", ""),
                                  exact=normalize_text(title_of(h.record)) == wanted), h.kind, h.record)
         for h in hits),
        key=lambda row: row[0], reverse=True,
    )
    top_score, top_kind, top = scored[0]
    if doc_chunks and doc_chunks[0]["score"] >= max(cfg.threshold_low, top_score - 0.1):
        strong_faqs = [row for row in scored[:2] if row[0] >= cfg.threshold_medium]
        return _answer_from_doc_chunks(session, user_message, text, lang, cfg, history, doc_chunks, faq_chosen=strong_faqs)

    band = grounding.band_for(top_score, cfg.threshold_high, cfg.threshold_medium, cfg.threshold_low)
    meta = {"followup": followup, "retrieved": len(hits)}

    if band == "very_low":
        ku_fact = _builtin_ku_institutional_reply(text)
        if ku_fact:
            return Reply(ku_fact, intent=ENQUIRY, band="high", score=0.85, grounded=True, topic="Kampala University Info", provider="fallback", language=lang, meta=meta)
        if _is_general_academic_query(text):
            return _answer_cs_tutor(session, user_message, text, lang, cfg)
        return _fallback_reply(lang, cfg, score=top_score, meta=meta)
    if band == "low":  # do not guess: show related verified topics and ask for more detail
        titles = "; ".join(dict.fromkeys(title_of(r) for _, _, r in scored[:3]))
        return Reply(canned.LOW[lang].format(titles=titles), band=band, score=top_score, escalation=True,
                     sources=[source_ref(r, k) for _, k, r in scored[:3]], language=lang, meta=meta)

    chosen = [row for row in scored[:MAX_SOURCES] if row[0] >= cfg.threshold_low] or [scored[0]]
    context_sources, refs, sanitised = [], [], False
    for index, (_, kind, record) in enumerate(chosen, start=1):
        clean, changed = injection.sanitize_source_text(text_of(record)[:4000])
        sanitised |= changed
        ref = source_ref(record, kind)
        refs.append(ref)
        context_sources.append({"id": f"S{index}", "title": _attr(title_of(record)), "department": _attr(ref["department"]),
                                "verified": ref["verified_date"] or "", "text": clean})
    meta["sanitised_source_text"] = sanitised
    base = dict(intent=ENQUIRY, band=band, score=top_score, grounded=True, sources=refs,
                topic=title_of(top)[:200], language=lang)
    closing = f"\n\n{canned.FOLLOW_UP[lang]}" if band == "medium" else ""

    if used_language != lang:  # never machine-translate official information
        body = f"{canned.ENGLISH_ONLY[lang]}\n\n{extract_text(context_sources[0]['text'])}"
        return Reply(body + closing, provider="fallback", meta={**meta, "source_language": used_language}, **base)

    provider = get_provider(cfg)
    if isinstance(provider, FallbackProvider):
        return Reply(extract_text(context_sources[0]["text"]) + closing, provider="fallback", meta=meta, **base)

    key = _cache_key(lang, text, chosen, cfg, provider) if (use_cache and cfg.cache_seconds and not followup) else None
    if key and (cached := cache.get(key)):
        return Reply(cached["text"] + closing, provider="cache", meta={**meta, "cached_from": cached["provider"]}, **base)

    system_prompt = cfg.system_prompt or DEFAULT_SYSTEM_PROMPT
    cohort_ctx = _student_cohort_context(session)
    if cohort_ctx:
        system_prompt = f"{system_prompt}\n\n{cohort_ctx}"
    context = {"system_prompt": system_prompt, "sources": context_sources, "language": lang,
               "temperature": cfg.temperature, "max_tokens": cfg.max_response_tokens}
    messages = [{"role": "user" if m.sender == ChatMessage.Sender.USER else "assistant",
                 "content": m.content[:2000]} for m in history] + [{"role": "user", "content": text}]
    started = time.monotonic()
    try:
        response = provider.generate_response(messages, context)
    except ProviderError as exc:
        _log_call(provider, session, ok=False, error_kind=exc.kind, started=started)
        logger.warning("AI provider failed: %s", exc.kind)
        return _degraded(lang, cfg, band, context_sources, base, {**meta, "degraded": True, "provider_error": exc.kind})
    _log_call(provider, session, ok=True, response=response, started=started)

    verified_text = extract_text(context_sources[0]["text"])
    answer = response.text
    if not injection.output_is_safe(answer, system_prompt, allowed_texts=[s["text"] for s in context_sources]):
        security_log.warning("Model output blocked: looked like a leak")
        return Reply(verified_text + closing, provider="fallback", meta={**meta, "blocked": "unsafe_output"}, **base)
    check = grounding.check_answer(answer, [s["text"] for s in context_sources], text)
    if not check.ok:
        logger.warning("Answer contained unsupported facts; replaced with verified text")
        return Reply(verified_text + closing, provider="fallback",
                     meta={**meta, "grounding_failed": True, "unsupported": check.unsupported}, **base)
    if is_schedule_query(text):
        answer = convert_schedule_tables_to_prose(answer, text, user=user_obj)
    if key:
        cache.set(key, {"text": answer, "provider": provider.name}, cfg.cache_seconds)
    return Reply(answer + closing, provider=provider.name, meta=meta, **base)


def _answer_cs_tutor(session, user_message, text, lang, cfg) -> Reply:
    """Solve fundamental Python, JS, Java, VB.NET, and Database problems simply."""
    provider = get_provider(cfg)
    if isinstance(provider, FallbackProvider):
        return Reply(
            _builtin_tutor_fallback(text),
            intent=ENQUIRY,
            band="high",
            score=0.9,
            grounded=True,
            topic="Academic & CS Tutor",
            provider="fallback",
            language=lang,
            meta={"cs_tutor": True, "built_in_tutor": True},
        )
    history = _history(session, user_message, cfg.history_turns)
    tutor_prompt = CS_TUTOR_SYSTEM_PROMPT
    cohort_ctx = _student_cohort_context(session)
    if cohort_ctx:
        tutor_prompt = f"{tutor_prompt}\n\n{cohort_ctx}"
    context = {
        "system_prompt": tutor_prompt,
        "sources": [],
        "language": lang,
        "temperature": 0.2,
        "max_tokens": cfg.max_response_tokens,
    }
    messages = [
        {"role": "user" if m.sender == ChatMessage.Sender.USER else "assistant", "content": m.content[:2000]}
        for m in history
    ] + [{"role": "user", "content": text}]
    started = time.monotonic()
    try:
        response = provider.generate_response(messages, context)
    except ProviderError as exc:
        _log_call(provider, session, ok=False, error_kind=exc.kind, started=started)
        return Reply(
            _builtin_tutor_fallback(text),
            intent=ENQUIRY,
            band="medium",
            score=0.8,
            grounded=True,
            topic="Academic & CS Tutor",
            provider="fallback",
            language=lang,
            meta={"cs_tutor": True, "provider_error": exc.kind, "built_in_tutor": True},
        )
    _log_call(provider, session, ok=True, response=response, started=started)
    answer_text = response.text
    if not injection.output_is_safe(answer_text, CS_TUTOR_SYSTEM_PROMPT):
        return Reply(
            _builtin_tutor_fallback(text),
            intent=ENQUIRY,
            band="medium",
            score=0.8,
            grounded=True,
            topic="Academic & CS Tutor",
            provider="fallback",
            language=lang,
            meta={"cs_tutor": True, "blocked": "unsafe_output", "built_in_tutor": True},
        )
    return Reply(
        answer_text,
        intent=ENQUIRY,
        band="high",
        score=1.0,
        grounded=True,
        topic="CS Fundamental Tutor",
        provider=provider.name,
        language=lang,
        meta={"cs_tutor": True},
    )


def _degraded(lang, cfg, band, context_sources, base, meta) -> Reply:
    """Provider unavailable: a strong verified match is still returned; otherwise be honest about the outage."""
    if band == "high":
        return Reply(extract_text(context_sources[0]["text"]), provider="fallback", meta=meta, **base)
    return Reply(canned.OUTAGE[lang], intent=ENQUIRY, band=band, score=base["score"], escalation=True,
                 language=lang, meta=meta)


def _build_reply(session, user_message, text, lang, cfg, use_cache) -> Reply:
    if lang not in cfg.supported_languages:
        return Reply(canned.UNSUPPORTED, intent="unsupported", language="en")
    intent = detect_intent(text)
    if intent == INJECTION:
        security_log.warning("Prompt-injection style message blocked")
        return Reply(canned.INJECTION[lang], intent=intent, language=lang, meta={"blocked": "injection"})
    if intent == "greeting":
        return Reply(canned.GREETING[lang], intent=intent, language=lang)
    if intent == "thanks":
        return Reply(canned.THANKS[lang], intent=intent, language=lang)
    if intent == ESCALATION:
        return Reply(canned.ESCALATE[lang], intent=intent, escalation=True, language=lang)
    query_doc_intent = classify_query_doc_intent(text)
    if _INLINE_QUIZ_RE.search(text or ""):
        return _answer_cs_tutor(session, user_message, text, lang, cfg)
    if (
        query_doc_intent in ("CODING", "GENERAL")
        and is_cs_fundamental_query(text)
        and not is_schedule_query(text)
        and not any(
            ku in (text or "").lower()
            for ku in ("kampala university", "tuition", "bursar", "ggaba", "luwero", "jinja", "masaka", "mutundwe")
        )
    ):
        pdf_hits = search_document_chunks(text, user=getattr(session, "user", None), limit=6)
        if pdf_hits and pdf_hits[0]["score"] >= max(0.30, cfg.threshold_low):
            return _answer_enquiry(session, user_message, text, lang, cfg, use_cache, pre_chunks=pdf_hits)
        return _answer_cs_tutor(session, user_message, text, lang, cfg)
    return _answer_enquiry(session, user_message, text, lang, cfg, use_cache)


def _touch_session(session, user_message, assistant, reply, lang) -> None:
    fields = ["updated_at", "last_message_at", "language"]
    session.last_message_at, session.language = assistant.created_at, lang
    if not session.title:
        session.title = user_message.content[:60]
        fields.append("title")
    if reply.grounded and reply.sources:
        session.category = reply.sources[0]["category"]
        fields.append("category")
    session.save(update_fields=fields)


def _suggested_help(text: str, reply: Reply) -> list[str]:
    """Always return exactly 3 short, clickable follow-up suggestions tailored to what the student just asked."""
    low = f"{text} {reply.topic}".lower()
    category = (reply.sources[0].get("category", "") if reply.sources else "").lower()

    if reply.meta.get("cs_tutor") or is_cs_fundamental_query(text):
        return [
            "Test me with a 3-question quiz",
            "Explain with a Java and C example",
            "Show a simple ATM machine program in Python",
        ]
    if any(k in low for k in ("fee", "tuition", "bank", "pay", "account", "loan", "cost")) or category == "fees":
        return [
            "Show Bachelor's tuition breakdown",
            "What are the official bank accounts for KU campuses?",
            "What are the functional fees and hostel costs?",
        ]
    if any(k in low for k in ("nurs", "midwif", "mutundwe")):
        return [
            "UNEB and tuition fees for Nursing & Midwifery",
            "Entry requirements for Diploma & Bachelor in Nursing",
            "Mutundwe School of Nursing bank account & contact",
        ]
    if any(k in low for k in ("admit", "admission", "require", "entry", "kcse", "apply", "bridge")) or category == "admissions":
        return [
            "Entry requirements for Diploma & Certificate programmes",
            "Show Bachelor's tuition breakdown",
            "Tell me about the Pre-University bridge course",
        ]
    if any(k in low for k in ("campus", "ggaba", "jinja", "masaka", "luwero", "luweero", "contact", "location")) or category == "campus":
        return [
            "Show Bachelor's tuition breakdown",
            "Official bank accounts for KU campuses",
            "Where can I check my final exam marks?",
        ]
    if any(k in low for k in ("hostel", "accommodat", "room", "meal")) or category == "accommodation":
        return [
            "Mandatory functional fees per semester",
            "Official bank accounts for paying fees",
            "Contacts for Ggaba Main Campus",
        ]
    return [
        "Show Bachelor's tuition breakdown",
        "Test me with a 3-question quiz",
        "Explain OOP classes and objects in Python",
    ]


def _track_gaps(text, lang, reply) -> None:
    """Unanswered enquiries become knowledge gaps; later answers to a known gap are counted. Never breaks chat."""
    try:
        from apps.knowledge_base import gaps

        if reply.intent == ENQUIRY and reply.band in ("very_low", "low") and not reply.meta.get("needs_context"):
            gaps.record_gap(text, lang, reply.score)
        elif reply.grounded:
            gaps.note_answered(text, lang)
    except Exception:  # noqa: BLE001
        logger.exception("Could not record knowledge gap")


def answer(session: ChatSession, raw_text, *, user_message: ChatMessage | None = None,
           replaces: ChatMessage | None = None) -> Turn:
    """Handle one user message and store both sides of the exchange.

    For a regeneration pass the original `user_message` and the assistant message it `replaces`.
    """
    cfg = AISettings.load()
    text = validate_message(raw_text)
    lang = detect_language(text)
    if user_message is None:
        user_message = ChatMessage.objects.create(session=session, sender=ChatMessage.Sender.USER,
                                                  content=text, language=lang)
    try:
        reply = _build_reply(session, user_message, text, lang, cfg, use_cache=replaces is None)
    except Exception:  # noqa: BLE001 - the person always gets a reply
        logger.exception("Chat pipeline failed")
        reply = Reply(canned.OUTAGE[lang], escalation=True, language=lang, meta={"error": "pipeline"})

    if replaces is None:
        _track_gaps(text, lang, reply)
    _apply_variation_notice(text, reply)
    reply.meta = {**(reply.meta or {}), "suggestions": _suggested_help(text, reply)}
    assistant = ChatMessage.objects.create(
        session=session, sender=ChatMessage.Sender.ASSISTANT, content=reply.text,
        language=reply.language or lang, intent=reply.intent, band=reply.band, score=reply.score,
        grounded=reply.grounded, sources=reply.sources, topic=reply.topic, provider=reply.provider,
        escalation_offered=reply.escalation, meta=reply.meta, regenerated_from=replaces,
    )
    if replaces is not None:
        replaces.superseded = True
        replaces.save(update_fields=["superseded"])
    _touch_session(session, user_message, assistant, reply, lang)
    return Turn(user_message, assistant)
