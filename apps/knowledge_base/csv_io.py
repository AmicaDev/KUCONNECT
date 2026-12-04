"""CSV import and export for FAQs. Imports always create DRAFT records."""
import csv
import io
from dataclasses import dataclass, field
from datetime import date

from django.db import transaction
from rest_framework.exceptions import ValidationError

from . import services
from .models import FAQ, Category, KnowledgeSource, Language, Status
from .text import contains_placeholder, normalize_text

MAX_BYTES = 1_000_000
MAX_ROWS = 1000
REQUIRED = ("question", "answer", "category")
EXPORT_COLUMNS = ["question", "answer", "category", "language", "keywords", "priority", "source",
                  "review_date", "effective_date", "status", "verified_date", "version"]
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


@dataclass
class ImportReport:
    total: int = 0
    valid: int = 0
    created: int = 0
    skipped_duplicates: int = 0
    errors: list = field(default_factory=list)
    dry_run: bool = False
    partial: bool = False

    def as_dict(self) -> dict:
        return {"total_rows": self.total, "valid_rows": self.valid, "created": self.created,
                "skipped_duplicates": self.skipped_duplicates, "errors": self.errors,
                "dry_run": self.dry_run, "partial": self.partial}


def _read_rows(file_obj) -> list[dict]:
    raw = file_obj.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValidationError({"file": ["The file is larger than 1 MB."]})
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValidationError({"file": ["The file must be UTF-8 encoded CSV."]}) from exc
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValidationError({"file": ["The file is empty."]})
    reader.fieldnames = [(h or "").strip().lower() for h in reader.fieldnames]
    missing = [c for c in REQUIRED if c not in reader.fieldnames]
    if missing:
        raise ValidationError({"file": [f"Missing required column(s): {', '.join(missing)}."]})
    rows = []
    try:
        for row in reader:
            rows.append(row)
            if len(rows) > MAX_ROWS:
                raise ValidationError({"file": [f"More than {MAX_ROWS} rows. Split the file."]})
    except csv.Error as exc:
        raise ValidationError({"file": ["The file is not valid CSV."]}) from exc
    return rows


def _parse_date(value: str):
    return date.fromisoformat(value) if value else None


def _clean_row(row: dict, categories: dict, sources: dict):
    """Return (cleaned kwargs, errors) for one row."""
    get = lambda name: (row.get(name) or "").strip()  # noqa: E731
    errors = []
    question, answer = get("question"), get("answer")
    if not question:
        errors.append(("question", "Required."))
    elif len(question) > 500:
        errors.append(("question", "Longer than 500 characters."))
    if not answer:
        errors.append(("answer", "Required."))
    elif len(answer) > 8000:
        errors.append(("answer", "Longer than 8000 characters."))
    keywords = get("keywords")
    if len(keywords) > 300:
        errors.append(("keywords", "Longer than 300 characters."))
    if contains_placeholder(question, answer, keywords):
        errors.append(("answer", "Contains an unfilled [placeholder]."))

    category = categories.get(get("category").lower())
    if category is None:
        errors.append(("category", "Unknown or inactive category."))
    language = get("language").lower() or Language.EN
    if language not in Language.values:
        errors.append(("language", f"Use one of: {', '.join(Language.values)}."))
    try:
        priority = int(get("priority") or 0)
        if not 0 <= priority <= 100:
            raise ValueError
    except ValueError:
        errors.append(("priority", "Use a whole number from 0 to 100."))
        priority = 0
    dates = {}
    for name in ("review_date", "effective_date"):
        try:
            dates[name] = _parse_date(get(name))
        except ValueError:
            errors.append((name, "Use the format YYYY-MM-DD."))
    source = None
    if get("source"):
        matches = sources.get(get("source").lower(), [])
        if len(matches) == 1:
            source = matches[0]
        else:
            errors.append(("source", "Unknown source." if not matches else "More than one source has this name."))

    cleaned = dict(question=question, answer=answer, keywords=keywords, category=category,
                   language=language, priority=priority, source=source, **dates)
    return cleaned, errors


def import_faqs(file_obj, actor, *, dry_run: bool = False, partial: bool = False) -> ImportReport:
    """Validate and import FAQs.

    All-or-nothing by default: if any row has an error, nothing is created. With partial=True the
    valid rows are created. Duplicates (same normalised question and language, not archived) are
    skipped, never overwritten.
    """
    rows = _read_rows(file_obj)
    report = ImportReport(total=len(rows), dry_run=dry_run, partial=partial)

    categories = {}
    for category in Category.objects.filter(is_active=True):
        categories[category.slug.lower()] = category
        categories[category.name.lower()] = category
    sources: dict = {}
    for source in KnowledgeSource.objects.all():
        sources.setdefault(source.name.lower(), []).append(source)
    seen = set(FAQ.objects.exclude(status=Status.ARCHIVED).values_list("language", "question_normalized"))

    to_create = []
    for number, row in enumerate(rows, start=2):  # row 1 is the header
        cleaned, errors = _clean_row(row, categories, sources)
        if errors:
            report.errors.extend({"row": number, "field": f, "detail": d} for f, d in errors)
            continue
        key = (cleaned["language"], normalize_text(cleaned["question"]))
        if key in seen:
            report.skipped_duplicates += 1
            continue
        seen.add(key)
        to_create.append((number, cleaned))
    report.valid = len(to_create)

    if dry_run or (report.errors and not partial):
        return report

    with transaction.atomic():
        for number, cleaned in to_create:
            try:
                with transaction.atomic():
                    services.save_record(FAQ(**cleaned), actor, note="CSV import")
                report.created += 1
            except ValidationError:
                report.errors.append({"row": number, "field": "question", "detail": "Duplicate or conflicting record."})
    return report


def _safe(value) -> str:
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(_FORMULA_PREFIXES) else text


def export_faqs(queryset) -> str:
    """CSV text for FAQs. Cells that could run as spreadsheet formulas are neutralised."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(EXPORT_COLUMNS)
    for faq in queryset.select_related("category", "source"):
        writer.writerow([_safe(v) for v in (
            faq.question, faq.answer, faq.category.slug, faq.language, faq.keywords, faq.priority,
            faq.source.name if faq.source_id else "", faq.review_date or "", faq.effective_date or "",
            faq.status, faq.verified_date or "", faq.version,
        )])
    return out.getvalue()
