"""Import the Markdown files in knowledge/ as DRAFT knowledge records.

File format (see knowledge/README.md):

    ---
    type: article            # article | faq | rules
    category: admissions
    language: en
    department: Admissions
    source: Admissions Office
    ---
    # Document title (ignored)
    ## Record title
    @review_date: 2026-12-01     (optional per-record settings, directly under the heading)
    Body text...

Every level-2 heading starts one record. The importer never sets a status other than DRAFT, never
verifies or publishes, and never changes live content unless explicitly told to (and then the
record goes back to review).
"""
import hashlib
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from django.db import transaction
from rest_framework.exceptions import ValidationError

from . import services
from .models import FAQ, Category, KnowledgeArticle, KnowledgeSource, Language
from .text import contains_placeholder, normalize_text

MAX_FILE_BYTES = 500_000
SKIPPED_FILES = {"readme.md"}
KINDS = ("faq", "article", "rules")
FRONT_KEYS = {"type", "category", "language", "department", "source", "reference", "review_date",
              "effective_date", "keywords", "priority"}
RECORD_KEYS = {"category", "review_date", "effective_date", "keywords", "priority", "summary"}
STATUS_LIKE_KEYS = {"status", "verified_by", "verified_date", "version", "last_reviewed_by",
                    "last_updated"}

_HEADING2 = re.compile(r"^##\s+(.+?)\s*#*\s*$")
_FENCE = re.compile(r"^\s*(```|~~~)")
_KEYLINE = re.compile(r"^([A-Za-z_]+)\s*:\s*(.*)$")


# ------------------------------------------------------------------ parsing (no database)


@dataclass
class ParsedRecord:
    title: str
    line: int
    lines: list = field(default_factory=list)
    meta: dict = field(default_factory=dict)
    body: str = ""


@dataclass
class ParsedFile:
    name: str
    kind: str | None = None
    meta: dict = field(default_factory=dict)
    records: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)


def _front_matter(lines, parsed):
    """Return (meta, index of first body line)."""
    if not lines or lines[0].strip() != "---":
        parsed.errors.append("Missing front matter. Start the file with a --- block.")
        return {}, 0
    meta = {}
    for index in range(1, len(lines)):
        raw = lines[index]
        if raw.strip() == "---":
            return meta, index + 1
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        match = _KEYLINE.match(raw.strip())
        if not match:
            parsed.errors.append(f"Front matter line {index + 1} is not 'key: value'.")
            continue
        key, value = match.group(1).lower(), match.group(2).strip()
        if key in meta:
            parsed.warnings.append(f"Front matter key '{key}' appears twice; the last value is used.")
        if key in STATUS_LIKE_KEYS:
            parsed.warnings.append(f"Front matter '{key}' ignored: the importer never sets verification or status.")
            continue
        if key not in FRONT_KEYS:
            parsed.warnings.append(f"Unknown front matter key '{key}' ignored.")
            continue
        meta[key] = value
    parsed.errors.append("Front matter is not closed with a second --- line.")
    return meta, len(lines)


def _record_meta(record, parsed):
    lines = record.lines
    while lines and (not lines[0].strip() or lines[0].lstrip().startswith("@")):
        raw = lines.pop(0).strip()
        if not raw:
            continue
        match = _KEYLINE.match(raw[1:])
        if not match:
            parsed.errors.append(f"Line {record.line}: '{record.title[:40]}' has a malformed @setting.")
        elif match.group(1).lower() in RECORD_KEYS:
            record.meta[match.group(1).lower()] = match.group(2).strip()
        else:
            parsed.warnings.append(f"'{record.title[:40]}': unknown @{match.group(1)} ignored.")
    record.body = "\n".join(lines).strip()


def parse_markdown(text: str, name: str) -> ParsedFile:
    parsed = ParsedFile(name=name)
    lines = text.splitlines()
    parsed.meta, start = _front_matter(lines, parsed)
    kind = parsed.meta.get("type", "").lower()
    if not parsed.errors and kind not in KINDS:
        parsed.errors.append("Front matter 'type' must be faq, article or rules.")
    parsed.kind = kind or None
    if parsed.errors or kind == "rules":
        return parsed

    in_fence, current = False, None
    for number, line in enumerate(lines[start:], start=start + 1):
        if _FENCE.match(line):
            in_fence = not in_fence
        heading = None if in_fence else _HEADING2.match(line)
        if heading:
            current = ParsedRecord(title=heading.group(1).strip(), line=number)
            parsed.records.append(current)
        elif current is not None:
            current.lines.append(line)
    for record in parsed.records:
        _record_meta(record, parsed)
        if not record.body:
            parsed.errors.append(f"Line {record.line}: '{record.title[:50]}' has no content.")
    if not parsed.records:
        parsed.warnings.append("No ## headings found, so there is nothing to import.")
    return parsed


# ------------------------------------------------------------------ planning


@dataclass
class Planned:
    action: str  # create | update | unchanged | skip_live | skip_duplicate | skip_placeholder
    record: ParsedRecord
    values: dict
    existing: object = None
    to_review: bool = False


@dataclass
class FileReport:
    name: str
    kind: str | None = None
    created: int = 0
    updated: int = 0
    unchanged: int = 0
    sent_to_review: int = 0
    skipped: list = field(default_factory=list)
    placeholder_records: int = 0
    warnings: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    note: str = ""

    @property
    def ok(self) -> bool:
        return not self.errors


@dataclass
class RunReport:
    files: list = field(default_factory=list)
    dry_run: bool = False

    @property
    def errors(self) -> list:
        return [f"{f.name}: {e}" for f in self.files for e in f.errors]

    def total(self, name: str) -> int:
        return sum(getattr(f, name) for f in self.files)


@dataclass
class Lookups:
    categories: dict
    faqs: dict
    articles: dict
    seen: dict = field(default_factory=dict)      # (kind, language, normalised title) -> file name
    hashes: dict = field(default_factory=dict)    # text hash -> "file: title"


def build_lookups() -> Lookups:
    categories = {}
    for category in Category.objects.filter(is_active=True):
        categories[category.slug.lower()] = category
        categories[category.name.lower()] = category
    faqs = {(f.language, f.question_normalized): f for f in FAQ.objects.exclude(status="ARCHIVED")}
    articles = {(a.language, normalize_text(a.title)): a
                for a in KnowledgeArticle.objects.exclude(status="ARCHIVED")}
    return Lookups(categories, faqs, articles)


def _ws(text) -> str:
    return " ".join((text or "").split())


def _parse_date(value: str):
    return date.fromisoformat(value) if value else None


def _values(parsed, record, lookups):
    errors = []
    meta = {**parsed.meta, **record.meta}
    is_faq = parsed.kind == "faq"
    title = re.sub(r"^\s*Q[:.]\s*", "", record.title, flags=re.IGNORECASE).strip() if is_faq else record.title
    if len(title) > (500 if is_faq else 200):
        errors.append("title is too long.")
    if len(record.body) > (8000 if is_faq else 50000):
        errors.append("content is too long.")
    category = lookups.categories.get((meta.get("category") or "").lower())
    if category is None:
        errors.append("unknown or missing category (create it with seed_categories or in admin).")
    language = (meta.get("language") or Language.EN).lower()
    if language not in Language.values:
        errors.append(f"language must be one of {', '.join(Language.values)}.")
    dates = {}
    for key in ("review_date", "effective_date"):
        try:
            dates[key] = _parse_date(meta.get(key, ""))
        except ValueError:
            errors.append(f"{key} must look like 2026-12-31.")
    priority = None
    if meta.get("priority"):
        try:
            priority = int(meta["priority"])
            if not 0 <= priority <= 100:
                raise ValueError
        except ValueError:
            errors.append("priority must be a whole number from 0 to 100.")
    keywords = meta.get("keywords") or None
    summary = meta.get("summary") or None
    if keywords and len(keywords) > 300:
        errors.append("keywords are longer than 300 characters.")
    if summary and len(summary) > 500:
        errors.append("summary is longer than 500 characters.")
    return errors, dict(title=title, body=record.body, category=category, language=language,
                        keywords=keywords, summary=summary, priority=priority, **dates)


def _differs(existing, is_faq, values) -> bool:
    """Compare only what the file actually states; anything it omits is left alone."""
    text_field = "answer" if is_faq else "content"
    if _ws(getattr(existing, text_field)) != _ws(values["body"]):
        return True
    if values["category"] is not None and existing.category_id != values["category"].id:
        return True
    extra = ("keywords", "priority") if is_faq else ("summary",)
    for name in (*extra, "effective_date"):
        if values[name] is not None and getattr(existing, name) != values[name]:
            return True
    return False


def plan_file(parsed, lookups, *, allow_review_changes, skip_placeholders):
    """Decide what to do with every record. Returns (plan, errors, warnings, placeholder count)."""
    plan, errors, warnings = [], [], list(parsed.warnings)
    is_faq = parsed.kind == "faq"
    pool = lookups.faqs if is_faq else lookups.articles
    keys_this_file, placeholders = {}, 0

    for record in parsed.records:
        label = f"line {record.line} '{record.title[:50]}'"
        problems, values = _values(parsed, record, lookups)
        if problems:
            errors.extend(f"{label}: {p}" for p in problems)
            continue
        norm = normalize_text(values["title"])
        key = (parsed.kind, values["language"], norm)
        if key in keys_this_file:
            errors.append(f"{label}: duplicate of line {keys_this_file[key]} in this file.")
            continue
        keys_this_file[key] = record.line
        has_placeholder = contains_placeholder(values["title"], values["body"], values["keywords"] or "")
        placeholders += has_placeholder

        if key in lookups.seen:
            warnings.append(f"{label}: already imported from {lookups.seen[key]}; skipped.")
            plan.append(Planned("skip_duplicate", record, values))
            continue
        if has_placeholder and skip_placeholders:
            plan.append(Planned("skip_placeholder", record, values))
            continue
        if not has_placeholder and len(norm) > 0:
            digest = hashlib.sha1(normalize_text(values["body"]).encode()).hexdigest()
            twin = lookups.hashes.get(digest)
            if twin and len(values["body"]) >= 30:
                warnings.append(f"{label}: has the same text as {twin}.")
            lookups.hashes.setdefault(digest, f"{parsed.name}: {values['title'][:50]}")

        existing = pool.get((values["language"], norm))
        if existing is None:
            plan.append(Planned("create", record, values))
        elif not _differs(existing, is_faq, values) and (
                existing.status in services.LIVE_STATUSES or values["review_date"] in (None, existing.review_date)):
            plan.append(Planned("unchanged", record, values, existing))
        elif existing.status in services.LIVE_STATUSES:
            if allow_review_changes:
                plan.append(Planned("update", record, values, existing, to_review=True))
            else:
                plan.append(Planned("skip_live", record, values, existing))
        else:
            plan.append(Planned("update", record, values, existing))
    return plan, errors, warnings, placeholders, keys_this_file


# ------------------------------------------------------------------ applying


def _source_for(parsed, dry_run):
    name = parsed.meta.get("source", "").strip()
    if not name:
        return None
    department = parsed.meta.get("department", "").strip()[:120]
    if dry_run:
        return KnowledgeSource.objects.filter(name=name[:200], department=department).first()
    source, _ = KnowledgeSource.objects.get_or_create(
        name=name[:200], department=department,
        defaults={"reference": parsed.meta.get("reference", "")[:200]},
    )
    return source


def _apply(parsed, plan, report, actor, source):
    is_faq = parsed.kind == "faq"
    note = f"Markdown import: {parsed.name}"
    for item in plan:
        v = item.values
        if item.action == "create":
            fields = dict(category=v["category"], language=v["language"], source=source,
                          effective_date=v["effective_date"], review_date=v["review_date"])
            if is_faq:
                record = FAQ(question=v["title"], answer=v["body"], keywords=v["keywords"] or "",
                             priority=v["priority"] or 0, **fields)
            else:
                record = KnowledgeArticle(title=v["title"], content=v["body"],
                                          summary=v["summary"] or "", **fields)
            services.save_record(record, actor, note=note)
        elif item.action == "update":
            record = item.existing
            record.category = v["category"]
            setattr(record, "answer" if is_faq else "content", v["body"])
            for name in (("keywords", "priority") if is_faq else ("summary",)) + ("effective_date",):
                if v[name] is not None:
                    setattr(record, name, v[name])
            if not item.to_review and v["review_date"] is not None:
                record.review_date = v["review_date"]
            if source is not None:
                record.source = source
            services.save_record(record, actor, note=note)


def _tally(report, plan):
    for item in plan:
        label = f"'{item.record.title[:50]}'"
        if item.action == "create":
            report.created += 1
        elif item.action == "update":
            report.updated += 1
            report.sent_to_review += item.to_review
        elif item.action == "unchanged":
            report.unchanged += 1
        elif item.action == "skip_live":
            report.skipped.append(f"{label} differs from live content; use --allow-review-changes to submit the change for review.")
        elif item.action == "skip_placeholder":
            report.skipped.append(f"{label} still contains placeholders.")
        elif item.action == "skip_duplicate":
            report.skipped.append(f"{label} duplicates a record from an earlier file.")


def import_directory(path, actor, *, files=None, dry_run=False, allow_review_changes=False,
                     skip_placeholders=False) -> RunReport:
    path = Path(path)
    run = RunReport(dry_run=dry_run)
    if not path.is_dir():
        raise ValidationError({"path": [f"Directory not found: {path}"]})
    candidates = sorted(p for p in path.glob("*.md") if p.name.lower() not in SKIPPED_FILES)
    if files:
        wanted = {f.lower() for f in files}
        missing = wanted - {p.name.lower() for p in candidates}
        if missing:
            raise ValidationError({"files": [f"Not found in {path}: {', '.join(sorted(missing))}"]})
        candidates = [p for p in candidates if p.name.lower() in wanted]

    lookups = build_lookups()
    for file_path in candidates:
        report = FileReport(name=file_path.name)
        run.files.append(report)
        try:
            raw = file_path.read_bytes()
            if len(raw) > MAX_FILE_BYTES:
                report.errors.append("File is larger than 500 KB.")
                continue
            parsed = parse_markdown(raw.decode("utf-8-sig"), file_path.name)
        except UnicodeDecodeError:
            report.errors.append("File is not UTF-8 text.")
            continue
        report.kind = parsed.kind
        report.warnings.extend(parsed.warnings)
        report.errors.extend(parsed.errors)
        if parsed.kind == "rules":
            report.note = "AI rules are not imported as knowledge. They feed the system prompt (Phase 6)."
            continue
        if report.errors:
            continue

        plan, errors, warnings, placeholders, keys = plan_file(
            parsed, lookups, allow_review_changes=allow_review_changes, skip_placeholders=skip_placeholders)
        report.errors.extend(errors)
        report.warnings = warnings
        report.placeholder_records = placeholders
        if report.errors:
            continue  # a file with any error imports nothing
        if not dry_run:
            try:
                with transaction.atomic():
                    _apply(parsed, plan, report, actor, _source_for(parsed, dry_run))
            except ValidationError as exc:
                report.errors.append(f"Could not save: {exc.detail}")
                continue
        _tally(report, plan)
        for key in keys:
            lookups.seen[(key[0], key[1], key[2])] = file_path.name
    return run
