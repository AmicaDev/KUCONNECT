import uuid
from datetime import date, datetime

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVector
from django.core.validators import MaxLengthValidator, MaxValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.text import slugify

from .text import normalize_text


class Status(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    PENDING_REVIEW = "PENDING_REVIEW", "Pending review"
    VERIFIED = "VERIFIED", "Verified"
    PUBLISHED = "PUBLISHED", "Published"
    EXPIRED = "EXPIRED", "Expired"
    ARCHIVED = "ARCHIVED", "Archived"


class Language(models.TextChoices):
    EN = "en", "English"
    SW = "sw", "Kiswahili"


def unique_slug(model, base: str, pk=None, max_length: int = 100) -> str:
    base = (slugify(base) or "item")[: max_length - 8]
    slug, n = base, 2
    while model.objects.filter(slug=slug).exclude(pk=pk).exists():
        slug = f"{base}-{n}"
        n += 1
    return slug


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True, blank=True)
    description = models.CharField(max_length=300, blank=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name_plural = "categories"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(Category, self.name, self.pk)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.name


class KnowledgeSource(models.Model):
    """Where a fact comes from: an office, document or publication."""

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    name = models.CharField(max_length=200)
    department = models.CharField(max_length=120, blank=True)
    reference = models.CharField(max_length=200, blank=True, help_text="Document title, section or date.")
    url = models.URLField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["name", "department"], name="kb_source_unique_name_dept")
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.department})" if self.department else self.name


class KnowledgeQuerySet(models.QuerySet):
    def public(self, on: date | None = None):
        """Records the public AI and website may use: published, verified, current, not demo."""
        today = on or timezone.localdate()
        qs = self.filter(
            status=Status.PUBLISHED, verified_date__isnull=False, review_date__gte=today
        ).filter(Q(effective_date__isnull=True) | Q(effective_date__lte=today))
        if not getattr(settings, "KNOWLEDGE_ALLOW_DEMO", False):
            qs = qs.exclude(is_demo=True)
        return qs


def record_constraints(prefix: str) -> list:
    """A published record must carry a verification date and a review date, enforced by the database."""
    return [
        models.CheckConstraint(
            condition=~Q(status=Status.PUBLISHED)
            | (Q(review_date__isnull=False) & Q(verified_date__isnull=False)),
            name=f"{prefix}_published_requires_verification",
        )
    ]


class KnowledgeRecord(models.Model):
    """Shared fields and workflow state for FAQs and articles."""

    CONTENT_FIELDS: tuple = ()   # a change to any of these sends live content back to review
    TEXT_FIELDS: tuple = ()      # free text checked for unfilled placeholders
    SNAPSHOT_FIELDS: tuple = ()

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="%(class)s_records")
    source = models.ForeignKey(
        KnowledgeSource, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="%(class)s_records",
    )
    language = models.CharField(max_length=2, choices=Language.choices, default=Language.EN)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    verified_date = models.DateField(null=True, blank=True)
    effective_date = models.DateField(null=True, blank=True)
    review_date = models.DateField(null=True, blank=True)
    version = models.PositiveIntegerField(default=1)
    published_at = models.DateTimeField(null=True, blank=True)
    is_demo = models.BooleanField(default=False, help_text="Sample content. Never shown in production.")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    content_edited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
        help_text="Who last changed the wording. They cannot verify it themselves.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = KnowledgeQuerySet.as_manager()

    class Meta:
        abstract = True

    @property
    def display_title(self) -> str:
        raise NotImplementedError

    def prepare(self) -> None:
        """Normalise derived fields before saving."""

    def save(self, *args, **kwargs):
        self.prepare()
        super().save(*args, **kwargs)

    def text_values(self) -> list[str]:
        return [getattr(self, name) or "" for name in self.TEXT_FIELDS]

    def snapshot(self) -> dict:
        data = {}
        for name in self.SNAPSHOT_FIELDS:
            value = getattr(self, name)
            data[name] = value.isoformat() if isinstance(value, (date, datetime)) else value
        data["category"] = self.category.slug
        data["source"] = self.source.name if self.source_id else None
        data["status"] = self.status
        return data


class FAQ(KnowledgeRecord):
    CONTENT_FIELDS = ("question", "answer", "category_id", "language", "effective_date")
    TEXT_FIELDS = ("question", "answer", "keywords")
    SNAPSHOT_FIELDS = ("question", "answer", "keywords", "priority", "language",
                       "effective_date", "review_date")

    question = models.CharField(max_length=500)
    question_normalized = models.CharField(max_length=500, editable=False)
    answer = models.TextField(validators=[MaxLengthValidator(8000)])
    keywords = models.CharField(max_length=300, blank=True, help_text="Comma-separated search terms.")
    priority = models.PositiveSmallIntegerField(default=0, validators=[MaxValueValidator(100)])

    class Meta:
        ordering = ["-priority", "question"]
        verbose_name = "FAQ"
        verbose_name_plural = "FAQs"
        indexes = [
            models.Index(fields=["status", "language"], name="kb_faq_status_lang_idx"),
            models.Index(fields=["review_date"], name="kb_faq_review_idx"),
            GinIndex(SearchVector("question", "keywords", "answer", config="english"),
                     name="kb_faq_fts_idx"),
        ]
        constraints = record_constraints("kb_faq") + [
            models.UniqueConstraint(
                fields=["language", "question_normalized"],
                condition=~Q(status=Status.ARCHIVED),
                name="kb_faq_unique_active_question",
            )
        ]

    @property
    def display_title(self) -> str:
        return self.question

    def prepare(self) -> None:
        self.question = self.question.strip()
        self.question_normalized = normalize_text(self.question)

    def __str__(self) -> str:
        return self.question[:80]


class KnowledgeArticle(KnowledgeRecord):
    CONTENT_FIELDS = ("title", "summary", "content", "category_id", "language", "effective_date")
    TEXT_FIELDS = ("title", "summary", "content")
    SNAPSHOT_FIELDS = ("title", "summary", "content", "language", "effective_date", "review_date")

    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    summary = models.CharField(max_length=500, blank=True)
    content = models.TextField(validators=[MaxLengthValidator(50000)])

    class Meta:
        ordering = ["title"]
        indexes = [
            models.Index(fields=["status", "language"], name="kb_article_status_lang_idx"),
            models.Index(fields=["review_date"], name="kb_article_review_idx"),
            GinIndex(SearchVector("title", "summary", "content", config="english"),
                     name="kb_article_fts_idx"),
        ]
        constraints = record_constraints("kb_article")

    @property
    def display_title(self) -> str:
        return self.title

    def prepare(self) -> None:
        self.title = self.title.strip()
        if not self.slug:
            self.slug = unique_slug(KnowledgeArticle, self.title, self.pk, max_length=220)

    def __str__(self) -> str:
        return self.title[:80]


class KnowledgeVersion(models.Model):
    """Snapshot of a record each time its content changes."""

    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveBigIntegerField()
    record = GenericForeignKey("content_type", "object_id")
    version = models.PositiveIntegerField()
    snapshot = models.JSONField()
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    change_note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-version"]
        indexes = [models.Index(fields=["content_type", "object_id"], name="kb_version_target_idx")]
        constraints = [
            models.UniqueConstraint(
                fields=["content_type", "object_id", "version"], name="kb_version_unique"
            )
        ]

    def __str__(self) -> str:
        return f"{self.content_type.model} {self.object_id} v{self.version}"


class KnowledgeGap(models.Model):
    """A question people ask that verified knowledge could not answer. Aggregated; never linked to a person."""

    class GapStatus(models.TextChoices):
        NEW = "NEW", "New"
        UNDER_REVIEW = "UNDER_REVIEW", "Under review"
        RESOLVED = "RESOLVED", "Resolved"
        IGNORED = "IGNORED", "Ignored"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    question = models.CharField(max_length=500, help_text="Representative wording, with personal details removed.")
    normalized = models.CharField(max_length=500, editable=False)
    language = models.CharField(max_length=2, choices=Language.choices, default=Language.EN)
    category_hint = models.CharField(max_length=100, blank=True)
    occurrences = models.PositiveIntegerField(default=1)
    answered = models.PositiveIntegerField(default=0, help_text="Times this question was later answered from verified records.")
    avg_confidence = models.FloatField(default=0.0, help_text="Average relative support score; not a probability.")
    first_asked = models.DateTimeField(default=timezone.now)
    last_asked = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=14, choices=GapStatus.choices, default=GapStatus.NEW)
    resolved_faq = models.ForeignKey(FAQ, null=True, blank=True, on_delete=models.SET_NULL, related_name="gaps")
    notes = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name="+")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-occurrences", "-last_asked"]
        indexes = [models.Index(fields=["status", "-occurrences"], name="kb_gap_status_occ_idx")]
        constraints = [
            models.UniqueConstraint(fields=["language", "normalized"], name="kb_gap_unique_question")
        ]

    def __str__(self) -> str:
        return f"{self.question[:60]} ({self.occurrences}x)"


class UploadedDocument(models.Model):
    class DocStatus(models.TextChoices):
        PENDING = "PENDING", "Pending Processing"
        PROCESSED = "PROCESSED", "Processed"
        READY = "READY", "Ready"
        FAILED = "FAILED", "Processing Failed"

    class ApprovalStatus(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PENDING_APPROVAL = "PENDING_APPROVAL", "Pending Approval"
        APPROVED = "APPROVED", "Approved & Live"
        ARCHIVED = "ARCHIVED", "Archived"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    title = models.CharField(max_length=200)
    file = models.FileField(upload_to="documents/%Y/%m/", blank=True, null=True)
    extracted_text = models.TextField(blank=True)
    chunk_count = models.PositiveIntegerField(default=0)
    page_count = models.PositiveIntegerField(default=0)
    file_size_bytes = models.PositiveIntegerField(default=0)
    content_type = models.CharField(max_length=100, default="text/plain")
    campus = models.CharField(max_length=60, default="ALL", blank=True, db_index=True)
    category_name = models.CharField(max_length=100, blank=True, default="")
    error_message = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=DocStatus.choices, default=DocStatus.PENDING)
    approval_status = models.CharField(
        max_length=20,
        choices=ApprovalStatus.choices,
        default=ApprovalStatus.APPROVED,
        db_index=True,
    )
    effective_from = models.DateField(null=True, blank=True)
    valid_until = models.DateField(null=True, blank=True, db_index=True)
    version = models.PositiveIntegerField(default=1)
    revision_history = models.JSONField(default=list, blank=True)
    department_scope = models.CharField(max_length=120, blank=True, default="")
    is_archived = models.BooleanField(default=False, db_index=True)
    institution_type = models.CharField(
        max_length=20,
        choices=[("UNIVERSITY", "University"), ("SECONDARY", "Secondary School")],
        default="UNIVERSITY",
        db_index=True,
    )
    course = models.ForeignKey(
        "quizzes.Course",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="lecture_documents",
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="uploaded_documents"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.title} ({self.status})"


class DocumentChunk(models.Model):
    """Persisted, page-aware text and table chunks digested from UploadedDocument files."""

    document = models.ForeignKey(UploadedDocument, on_delete=models.CASCADE, related_name="chunks")
    chunk_index = models.PositiveIntegerField(default=0)
    page_number = models.PositiveIntegerField(default=1)
    heading = models.CharField(max_length=240, blank=True, default="")
    content = models.TextField()
    normalized_content = models.TextField(blank=True, default="")
    token_estimate = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["document_id", "chunk_index"]
        indexes = [
            models.Index(fields=["document", "chunk_index"], name="kb_chunk_doc_idx"),
            models.Index(fields=["document", "page_number"], name="kb_chunk_doc_page_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.document.title} [p.{self.page_number} #{self.chunk_index}]"


class GeneratedFAQ(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft Suggestion"
        APPROVED = "APPROVED", "Approved to Knowledge Base"
        REJECTED = "REJECTED", "Rejected"

    source_document = models.ForeignKey(
        UploadedDocument, null=True, blank=True, on_delete=models.SET_NULL, related_name="generated_faqs"
    )
    source_gap = models.ForeignKey(
        KnowledgeGap, null=True, blank=True, on_delete=models.SET_NULL, related_name="generated_faqs"
    )
    question = models.CharField(max_length=500)
    suggested_answer = models.TextField()
    category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    confidence_score = models.FloatField(default=0.85)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    approved_faq = models.ForeignKey(FAQ, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-confidence_score", "-created_at"]

    def __str__(self) -> str:
        return f"Generated FAQ: {self.question[:60]} [{self.status}]"


class CommunityContribution(models.Model):
    class ReviewStatus(models.TextChoices):
        PENDING_REVIEW = "PENDING_REVIEW", "Pending Staff Review"
        APPROVED = "APPROVED", "Approved & Published"
        REJECTED = "REJECTED", "Rejected"

    contributor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="knowledge_contributions"
    )
    title = models.CharField(max_length=200)
    category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    suggested_question = models.CharField(max_length=500)
    suggested_answer = models.TextField()
    consent_given = models.BooleanField(
        default=False,
        help_text="Explicit consent granted under Uganda Data Protection and Privacy Act 2019."
    )
    status = models.CharField(max_length=20, choices=ReviewStatus.choices, default=ReviewStatus.PENDING_REVIEW)
    reviewer_notes = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="reviewed_contributions"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Contribution #{self.id}: {self.title} [{self.status}]"


