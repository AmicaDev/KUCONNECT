"""Search over public knowledge only. The AI layer (Phase 6) calls search_public()."""
import operator
from dataclasses import dataclass
from functools import reduce

from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.db.models import F

from .models import FAQ, KnowledgeArticle
from .text import normalize_text

MAX_QUERY_LENGTH = 300
MAX_OR_TERMS = 8
FAQ_FIELDS = ("question", "keywords", "answer")
ARTICLE_FIELDS = ("title", "summary", "content")


@dataclass(frozen=True)
class Hit:
    kind: str            # "faq" or "article"
    record: object
    score: float         # relative ranking only, not a probability of being correct
    strict: bool         # True when every search term matched, False for the looser fallback


def _config(language) -> str:
    # PostgreSQL has no Kiswahili dictionary, so non-English text uses the plain 'simple' config.
    return "english" if language in (None, "", "en") else "simple"


def _ranked(base, fields, query, config, language, category, limit):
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


def _collect(query, config, wanted, language, category, limit, kinds, strict):
    hits = []
    if "faq" in kinds:
        for record in _ranked(FAQ.objects.public(), FAQ_FIELDS, query, config, language, category, limit):
            boost = 1.0 if record.question_normalized == wanted else 0.0
            hits.append(Hit("faq", record, float(record.rank) + boost + min(record.priority, 100) / 10000, strict))
    if "article" in kinds:
        for record in _ranked(KnowledgeArticle.objects.public(), ARTICLE_FIELDS, query, config,
                              language, category, limit):
            boost = 1.0 if normalize_text(record.title) == wanted else 0.0
            hits.append(Hit("article", record, float(record.rank) + boost, strict))
    return hits


def search_public(query, *, language=None, category=None, limit=5, kinds=("faq", "article")) -> list[Hit]:
    """Return the best published, verified, current records for a question.

    First every term must match. If nothing does, any significant term may match (strict=False),
    so callers can apply a stricter confidence threshold to those weaker hits.
    """
    query = (query or "").replace("\x00", "").strip()[:MAX_QUERY_LENGTH]  # PostgreSQL rejects NUL
    wanted = normalize_text(query)
    if len(wanted) < 2:
        return []
    config = _config(language)

    strict_query = SearchQuery(query, config=config, search_type="websearch")
    hits = _collect(strict_query, config, wanted, language, category, limit, kinds, True)

    if not hits:
        terms = [t for t in dict.fromkeys(wanted.split()) if len(t) >= 3][:MAX_OR_TERMS]
        if terms:
            loose = reduce(operator.or_, [SearchQuery(t, config=config) for t in terms])
            hits = _collect(loose, config, wanted, language, category, limit, kinds, False)

    hits.sort(key=lambda h: h.score, reverse=True)
    return hits[:limit]
