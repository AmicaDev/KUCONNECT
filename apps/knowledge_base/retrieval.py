"""Search over public knowledge and indexed RAG document chunks (PostgreSQL + SQLite)."""
import operator
import re
from dataclasses import dataclass
from functools import reduce

from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.db import connection
from django.db.models import F, Q
from django.utils import timezone

from .document_parser import digest_uploaded_document, is_binary_pdf_garbage
from .models import FAQ, DocumentChunk, KnowledgeArticle, UploadedDocument
from .text import normalize_text

MAX_QUERY_LENGTH = 300
MAX_OR_TERMS = 8
FAQ_FIELDS = ("question", "keywords", "answer")
ARTICLE_FIELDS = ("title", "summary", "content")

_CAMPUS_KEYWORDS = {
    "ggaba": "Ggaba",
    "luwero": "Luwero",
    "luweero": "Luwero",
    "jinja": "Jinja",
    "masaka": "Masaka",
    "mutundwe": "Mutundwe",
}

_RAG_SYNONYMS = {
    "fee": ("tuition", "fees", "ugx", "payment", "bursar"),
    "fees": ("tuition", "fee", "ugx", "payment", "bursar"),
    "tuition": ("fees", "fee", "ugx", "payment"),
    "timetable": ("schedule", "time", "venue", "room", "lecture", "exam"),
    "timetables": ("schedule", "timetable", "venue", "room"),
    "schedule": ("timetable", "venue", "room", "day"),
    "teach": ("lecturer", "timetable", "schedule", "course"),
    "teaches": ("lecturer", "timetable", "schedule", "course"),
    "lecturer": ("teaches", "timetable", "schedule", "course"),
    "venue": ("room", "lab", "hall", "timetable", "schedule"),
    "class": ("lecture", "timetable", "venue", "schedule"),
    "classes": ("lecture", "timetable", "venue", "schedule"),
    "study": ("timetable", "lecture", "schedule", "course"),
    "monday": ("timetable", "schedule", "lecture"),
    "tuesday": ("timetable", "schedule", "lecture"),
    "wednesday": ("timetable", "schedule", "lecture"),
    "thursday": ("timetable", "schedule", "lecture"),
    "friday": ("timetable", "schedule", "lecture"),
    "saturday": ("timetable", "schedule", "lecture"),
    "sunday": ("timetable", "schedule", "lecture"),
    "graduation": ("circular", "convocation", "clearance", "senate", "ceremony"),
    "retake": ("supplementary", "resit", "repeat"),
    "exam": ("examination", "timetable", "permit", "marks"),
    "exams": ("examination", "timetable", "permit", "marks"),
    "circular": ("notice", "memo", "announcement", "senate", "graduation"),
}


_DOC_TIMETABLE_RE = re.compile(r"\b(?:time\s*table|timetable|lecture\s+schedule|exam\s+schedule|teaching\s+schedule)\b|schedule\s+entry\s*\(", re.I)
_DOC_FEES_RE = re.compile(r"\b(?:fee|fees|tuition|bursar|bank\s+account|hostel\s+fee|functional\s+fee|retake\s+fee)\b", re.I)
_DOC_CIRCULAR_RE = re.compile(r"\b(?:circular|senate|memo|notice|graduation|academic\s+calendar|handbook|policy|clearance|exam\s+permit|admission)\b", re.I)
_DOC_NOTES_META_RE = re.compile(r"\b(?:lecture\s*note|notes|tutorial|handout|programming|python|java|javascript|c\+\+|algorithms|data\s+structures|module)\b", re.I)
_DOC_NOTES_CODE_RE = re.compile(r"(?:```|\bdef\s+\w+\s*\(|\bimport\s+\w+|\bprint\s*\(|\bpublic\s+static\s+void\b|\bfunction\s+\w+\s*\()", re.I)

_Q_TIMETABLE_RE = re.compile(
    r"\b(?:time\s*table|timetable|lecture\s+schedule|exam\s+schedule|schedule|lecturer|assigned\s+for|"
    r"who\s+teaches|when\s+does\b.*\bteach|venue|monday|tuesday|wednesday|thursday|friday|saturday|sunday|"
    r"what\s+do\s+we\s+study|what\s+classes|when\s+is\s+(?:web\s+design|data\s+structures|database|python\s+programming))\b",
    re.I,
)
_Q_FEES_RE = re.compile(r"\b(?:fee|fees|tuition|bursar|bank\s+account|how\s+much|hostel|functional\s+fee|retake\s+fee|payment)\b", re.I)
_Q_CIRCULAR_RE = re.compile(
    r"\b(?:graduation|convocation|circular|exam\s+permit|registration\s+deadline|dead\s+year|"
    r"clearance|senate|calendar|admission|requirements|intake|semester\s+start|semester\s+end|policy|hostel)\b",
    re.I,
)
_Q_CODING_RE = re.compile(
    r"\b(?:in\s+python|in\s+java|in\s+javascript|in\s+c\+\+|in\s+c\b|python|java|javascript|typescript|"
    r"c\+\+|sql|html|css|php|syntax|code|program|programming|function|functions|loop|loops|array|arrays|"
    r"dictionary|dictionaries|oop|class|classes|object|objects|pointer|pointers|recursion|debug|error|traceback|"
    r"atm\s+machine|area\s+of)\b",
    re.I,
)


def classify_document_type(title: str, category_name: str = "", content_sample: str = "") -> str:
    """Classify an uploaded document into TIMETABLE, FEES, CIRCULAR, NOTES, or GENERAL."""
    meta = f"{title} {category_name}".strip()
    if _DOC_TIMETABLE_RE.search(meta) or "schedule entry (" in (content_sample or "").lower():
        return "TIMETABLE"
    if _DOC_FEES_RE.search(meta):
        return "FEES"
    if _DOC_CIRCULAR_RE.search(meta):
        return "CIRCULAR"
    if _DOC_NOTES_META_RE.search(meta) or _DOC_NOTES_CODE_RE.search(content_sample or ""):
        return "NOTES"
    return "GENERAL"


def classify_query_doc_intent(query_text: str) -> str:
    """Detect whether a user query targets TIMETABLE, FEES, CIRCULAR, CODING (notes), or GENERAL."""
    q = (query_text or "").strip()
    if not q:
        return "GENERAL"
    if _Q_TIMETABLE_RE.search(q):
        return "TIMETABLE"
    if _Q_FEES_RE.search(q):
        return "FEES"
    if _Q_CIRCULAR_RE.search(q):
        return "CIRCULAR"
    if _Q_CODING_RE.search(q):
        return "CODING"
    if re.search(r"\b(?:when\s+is|when\s+does|who\s+teaches|where\s+is)\b", q, re.I):
        return "TIMETABLE"
    return "GENERAL"

_PRIVILEGED_ROLES = frozenset({
    "ADMIN",
    "SUPERADMIN",
    "KNOWLEDGE_ADMIN",
    "DEVELOPER",
    "MODERATOR",
    "STAFF",
    "LECTURER",
    "TEACHER",
})


@dataclass(frozen=True)
class Hit:
    kind: str            # "faq" or "article"
    record: object
    score: float         # relative ranking only, not a probability of being correct
    strict: bool         # True when every search term matched, False for the looser fallback


def _config(language) -> str:
    # PostgreSQL has no Kiswahili dictionary, so non-English text uses the plain 'simple' config.
    return "english" if language in (None, "", "en") else "simple"


def _ranked_postgres(base, fields, query, config, language, category, limit):
    qs = base
    if language:
        qs = qs.filter(language=language)
    if category:
        qs = qs.filter(category__slug=category)
    vector = SearchVector(*fields, config=config)
    return list(
        qs.select_related("category", "source")
        .annotate(vector=vector)
        .annotate(rank=SearchRank(F("vector"), query))
        .filter(vector=query)
        .order_by("-rank")[:limit]
    )


def _ranked_sqlite(base, fields, terms, language, category, limit, require_all: bool):
    qs = base
    if language:
        qs = qs.filter(language=language)
    if category:
        qs = qs.filter(category__slug=category)
    if terms:
        term_filters = []
        for term in terms:
            per_field = reduce(operator.or_, [Q(**{f"{f}__icontains": term}) for f in fields])
            term_filters.append(per_field)
        combined = reduce(operator.and_ if require_all else operator.or_, term_filters)
        qs = qs.filter(combined)
    candidates = list(qs.select_related("category", "source")[: limit * 6])
    scored = []
    for record in candidates:
        blob = " ".join(str(getattr(record, f, "") or "") for f in fields).lower()
        hits = sum(1 for t in terms if t in blob)
        if hits > 0:
            record.rank = round(hits / max(1, len(terms)), 4)
            scored.append(record)
    scored.sort(key=lambda r: r.rank, reverse=True)
    return scored[:limit]


def _collect_postgres(query, config, wanted, language, category, limit, kinds, strict):
    hits = []
    if "faq" in kinds:
        for record in _ranked_postgres(FAQ.objects.public(), FAQ_FIELDS, query, config, language, category, limit):
            boost = 1.0 if record.question_normalized == wanted else 0.0
            hits.append(Hit("faq", record, float(record.rank) + boost + min(record.priority, 100) / 10000, strict))
    if "article" in kinds:
        for record in _ranked_postgres(
            KnowledgeArticle.objects.public(), ARTICLE_FIELDS, query, config, language, category, limit
        ):
            boost = 1.0 if normalize_text(record.title) == wanted else 0.0
            hits.append(Hit("article", record, float(record.rank) + boost, strict))
    return hits


def _collect_sqlite(terms, wanted, language, category, limit, kinds, strict):
    hits = []
    if "faq" in kinds:
        for record in _ranked_sqlite(FAQ.objects.public(), FAQ_FIELDS, terms, language, category, limit, strict):
            boost = 1.0 if record.question_normalized == wanted else 0.0
            hits.append(Hit("faq", record, float(record.rank) + boost + min(record.priority, 100) / 10000, strict))
    if "article" in kinds:
        for record in _ranked_sqlite(
            KnowledgeArticle.objects.public(), ARTICLE_FIELDS, terms, language, category, limit, strict
        ):
            boost = 1.0 if normalize_text(record.title) == wanted else 0.0
            hits.append(Hit("article", record, float(record.rank) + boost, strict))
    return hits


def search_public(query, *, language=None, category=None, limit=5, kinds=("faq", "article")) -> list[Hit]:
    """Return the best published, verified, current records for a question (PostgreSQL + SQLite)."""
    query = (query or "").replace("\x00", "").strip()[:MAX_QUERY_LENGTH]  # PostgreSQL rejects NUL
    wanted = normalize_text(query)
    if len(wanted) < 2:
        return []

    if connection.vendor == "postgresql":
        config = _config(language)
        strict_query = SearchQuery(query, config=config, search_type="websearch")
        hits = _collect_postgres(strict_query, config, wanted, language, category, limit, kinds, True)
        if not hits:
            terms = [t for t in dict.fromkeys(wanted.split()) if len(t) >= 3][:MAX_OR_TERMS]
            if terms:
                loose = reduce(operator.or_, [SearchQuery(t, config=config) for t in terms])
                hits = _collect_postgres(loose, config, wanted, language, category, limit, kinds, False)
    else:
        terms = [t for t in dict.fromkeys(wanted.split()) if len(t) >= 2][:MAX_OR_TERMS]
        hits = _collect_sqlite(terms, wanted, language, category, limit, kinds, True) if terms else []
        if not hits and terms:
            loose_terms = [t for t in terms if len(t) >= 3] or terms
            hits = _collect_sqlite(loose_terms, wanted, language, category, limit, kinds, False)

    hits.sort(key=lambda h: h.score, reverse=True)
    return hits[:limit]


def _ensure_legacy_chunks_indexed() -> None:
    """Lazy-index active approved documents that predate DocumentChunk so they remain searchable."""
    pending_docs = (
        UploadedDocument.objects.filter(
            status__in=[UploadedDocument.DocStatus.READY, UploadedDocument.DocStatus.PROCESSED],
            approval_status=UploadedDocument.ApprovalStatus.APPROVED,
            is_archived=False,
            chunks__isnull=True,
        )[:10]
    )
    for doc in pending_docs:
        if doc.file or (doc.extracted_text and not is_binary_pdf_garbage(doc.extracted_text)):
            digest_uploaded_document(doc)


def _detect_mentioned_campus(norm_query: str) -> str:
    for kw, canonical in _CAMPUS_KEYWORDS.items():
        if re.search(rf"\b{re.escape(kw)}\b", norm_query):
            return canonical
    return ""


def _user_campus_and_privilege(user) -> tuple[str, bool]:
    if not user or not getattr(user, "is_authenticated", False):
        return "", False
    role = (getattr(user, "role", "") or "").upper()
    is_privileged = bool(getattr(user, "is_staff", False) or role in _PRIVILEGED_ROLES)
    prof = getattr(user, "student_profile", None)
    user_campus = (getattr(prof, "campus", "") or "").strip() if prof else ""
    if user_campus.lower() in ("", "all", "all campuses", "kampala university"):
        user_campus = ""
    return user_campus, is_privileged


def search_document_chunks(
    query: str,
    *,
    user=None,
    campus: str | None = None,
    institution_type: str | None = None,
    limit: int = 4,
) -> list[dict]:
    """Search active, approved, non-expired DocumentChunk rows across PostgreSQL and SQLite."""
    from apps.chatbot import grounding

    clean_q = (query or "").replace("\x00", "").strip()[:MAX_QUERY_LENGTH]
    norm_q = normalize_text(clean_q)
    if len(norm_q) < 2:
        return []

    _ensure_legacy_chunks_indexed()

    today = timezone.localdate()
    sig_terms = grounding.significant_terms(clean_q)
    base_terms = sig_terms or [w for w in norm_q.split() if len(w) >= 2]
    if not base_terms:
        return []

    expanded_terms = list(dict.fromkeys(base_terms))
    for t in list(base_terms):
        for syn in _RAG_SYNONYMS.get(t, ()):
            if syn not in expanded_terms:
                expanded_terms.append(syn)
    search_terms = [t for t in expanded_terms if len(t) >= 2][:12]

    qs = (
        DocumentChunk.objects.select_related("document", "document__course")
        .filter(
            document__status__in=[UploadedDocument.DocStatus.READY, UploadedDocument.DocStatus.PROCESSED],
            document__approval_status=UploadedDocument.ApprovalStatus.APPROVED,
            document__is_archived=False,
        )
        .filter(Q(document__valid_until__isnull=True) | Q(document__valid_until__gte=today))
        .filter(Q(document__effective_from__isnull=True) | Q(document__effective_from__lte=today))
    )

    if institution_type in ("UNIVERSITY", "SECONDARY"):
        qs = qs.filter(document__institution_type=institution_type)

    user_campus, is_privileged = _user_campus_and_privilege(user)
    user_year = None
    if user and getattr(user, "is_authenticated", False):
        prof = getattr(user, "student_profile", None)
        if prof and getattr(prof, "year_of_study", None):
            user_year = int(prof.year_of_study)
    explicit_year_match = re.search(r"\b(?:year|yr)\s*([1-8])\b", norm_q)
    mentioned_campus = _detect_mentioned_campus(norm_q)
    explicit_campus = (campus or "").strip()

    if not is_privileged:
        allowed_campuses = {"", "ALL", "Kampala University"}
        if user_campus:
            allowed_campuses.add(user_campus)
        if mentioned_campus:
            allowed_campuses.add(mentioned_campus)
        if explicit_campus and explicit_campus.lower() not in ("all", "kampala university"):
            allowed_campuses.add(explicit_campus)
        # Only enforce campus filter when user has a campus or asked about a specific campus
        if user_campus or mentioned_campus or explicit_campus:
            campus_q = reduce(operator.or_, [Q(document__campus__iexact=c) for c in allowed_campuses])
            qs = qs.filter(campus_q)

    term_filters = [
        Q(normalized_content__icontains=t)
        | Q(document__title__icontains=t)
        | Q(document__category_name__icontains=t)
        for t in search_terms
    ]
    if term_filters:
        qs = qs.filter(reduce(operator.or_, term_filters))

    candidates = list(qs.order_by("-document__updated_at", "chunk_index")[:120])
    if not candidates:
        return []

    weighted_terms = [(t, 1.0) for t in base_terms] + [
        (t, 0.35) for t in search_terms if t not in base_terms
    ]
    code_tokens = [
        c.lower()
        for c in re.findall(r"\b[a-zA-Z]{2,6}[-\s]?\d{2,4}(?:-\d+)?\b", clean_q)
    ]
    preferred_campus = (explicit_campus or mentioned_campus or user_campus).lower()
    query_intent = classify_query_doc_intent(clean_q)
    admin_intent = query_intent in ("TIMETABLE", "CIRCULAR", "FEES")

    candidate_docs: list[tuple[DocumentChunk, str]] = [
        (ch, classify_document_type(ch.document.title, ch.document.category_name, ch.content[:450]))
        for ch in candidates
    ]
    if admin_intent and any(dtype != "NOTES" for _, dtype in candidate_docs):
        candidate_docs = [(ch, dtype) for ch, dtype in candidate_docs if dtype != "NOTES"]

    scored: list[tuple[float, DocumentChunk, str]] = []
    seen_texts: set[str] = set()
    sig_3 = [t for t in base_terms if len(t) >= 3]
    for ch, doc_type in candidate_docs:
        doc = ch.document
        title_blob = f"{doc.title} {doc.category_name} {ch.heading}".strip()
        base_score = grounding.support_score(weighted_terms, title_blob, ch.content)
        norm_body = ch.normalized_content or normalize_text(ch.content)
        norm_heading = normalize_text(f"{ch.heading} {doc.title}")

        heading_matches = sum(1 for t in sig_3 if t in norm_heading)
        heading_bonus = round(0.18 * (heading_matches / max(1, len(sig_3))), 4) if heading_matches else 0.0
        exact_code_bonus = 0.18 if (code_tokens and any(c in ch.content.lower() or c in doc.title.lower() for c in code_tokens)) else 0.0
        phrase_bonus = 0.14 if (len(base_terms) >= 2 and " ".join(base_terms[:2]) in norm_body) else 0.0
        campus_val = (doc.campus or "ALL").strip()
        campus_bonus = 0.12 if (preferred_campus and campus_val.lower() == preferred_campus) else 0.0
        year_bonus = 0.0
        if not explicit_year_match and user_year:
            yr_pat = rf"\b(?:year|yr)\s*{user_year}\b"
            if re.search(yr_pat, norm_heading) or re.search(yr_pat, norm_body):
                year_bonus = 0.08

        intent_adj = 0.0
        if query_intent == "CODING":
            if doc_type == "NOTES":
                intent_adj = 0.22
            elif doc_type == "TIMETABLE":
                intent_adj = -0.15
        elif admin_intent:
            if doc_type == query_intent:
                intent_adj = 0.22
            elif doc_type in ("TIMETABLE", "CIRCULAR", "FEES"):
                intent_adj = 0.08
            elif doc_type == "NOTES":
                intent_adj = -0.45

        total_score = round(
            max(0.0, min(1.0, base_score + heading_bonus + exact_code_bonus + phrase_bonus + campus_bonus + year_bonus + intent_adj)),
            4,
        )
        if total_score < 0.24:
            continue
        dedup_key = f"{doc.id}:{ch.page_number}:{ch.chunk_index}:{norm_body[:90]}"
        if dedup_key in seen_texts:
            continue
        seen_texts.add(dedup_key)
        scored.append((total_score, ch, doc_type))

    if not scored:
        return []

    scored.sort(key=lambda item: item[0], reverse=True)
    top_score, top_ch, _ = scored[0]
    min_rel_score = max(0.24, top_score * (0.42 if query_intent == "TIMETABLE" else 0.52))
    focused = [
        (score, ch, doc_type)
        for score, ch, doc_type in scored
        if score >= min_rel_score
        or (ch.document_id == top_ch.document_id and ch.heading and ch.heading == top_ch.heading and score >= 0.24)
    ]

    results = []
    for score, ch, doc_type in focused[:limit]:
        doc = ch.document
        doc_campus = (doc.campus or "ALL").strip() or "ALL"
        results.append(
            {
                "id": f"DOC{doc.id}_P{ch.page_number}_C{ch.chunk_index}",
                "kind": "rag_document",
                "document_id": doc.id,
                "public_id": str(doc.public_id),
                "title": doc.title,
                "heading": ch.heading or "",
                "page_number": ch.page_number,
                "chunk_index": ch.chunk_index,
                "campus": doc_campus,
                "doc_type": doc_type,
                "category": (doc.category_name or "rag").lower(),
                "department": (
                    doc.course.name
                    if doc.course
                    else (doc.department_scope or doc.category_name or "Knowledge Base")
                ),
                "source_name": doc.title,
                "verified_date": doc.updated_at.date().isoformat() if doc.updated_at else "",
                "score": score,
                "text": ch.content[:2400],
            }
        )
    return results
