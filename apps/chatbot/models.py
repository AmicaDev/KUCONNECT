import hashlib

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

DEFAULT_FALLBACK_MESSAGE = (
    "I don't currently have verified information about that in the KU ChatApp knowledge base. "
    "I can help you contact Kampala University support for official clarification."
)


def default_languages() -> list:
    return ["en", "sw"]


class AISettings(models.Model):
    """The single row of assistant settings. Credentials are never stored here; they stay in the environment."""

    PROVIDERS = [
        ("", "Use AI_PROVIDER from the environment"),
        ("openai", "OpenAI (or a compatible server)"),
        ("gemini", "Google Gemini"),
        ("fallback", "Verified answers only (no AI provider)"),
    ]

    enabled = models.BooleanField(default=True, help_text="Off means verified answers only, with no AI provider calls.")
    provider = models.CharField(max_length=16, choices=PROVIDERS, blank=True, default="")
    model = models.CharField(max_length=100, blank=True, help_text="Blank uses OPENAI_MODEL or GEMINI_MODEL from the environment.")
    temperature = models.FloatField(default=0.2, validators=[MinValueValidator(0.0), MaxValueValidator(2.0)])
    max_response_tokens = models.PositiveIntegerField(default=600, validators=[MinValueValidator(50), MaxValueValidator(2000)])
    threshold_high = models.FloatField(default=0.75, validators=[MinValueValidator(0.0), MaxValueValidator(1.0)])
    threshold_medium = models.FloatField(default=0.5, validators=[MinValueValidator(0.0), MaxValueValidator(1.0)])
    threshold_low = models.FloatField(default=0.3, validators=[MinValueValidator(0.0), MaxValueValidator(1.0)])
    fallback_message = models.TextField(default=DEFAULT_FALLBACK_MESSAGE)
    supported_languages = models.JSONField(default=default_languages)
    system_prompt = models.TextField(blank=True, help_text="Blank uses the built-in prompt. Changes are audited.")
    history_turns = models.PositiveSmallIntegerField(default=6, validators=[MaxValueValidator(20)],
                                                     help_text="How many earlier question-and-answer pairs the assistant sees.")
    cache_seconds = models.PositiveIntegerField(default=3600, help_text="0 turns answer caching off.")
    citation_strictness = models.CharField(
        max_length=16,
        choices=[("STRICT", "Strict"), ("BALANCED", "Balanced"), ("FLEXIBLE", "Flexible")],
        default="BALANCED",
    )
    group_ai_enabled = models.BooleanField(default=True)
    group_ai_auto_reply_rules = models.JSONField(default=list, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                   on_delete=models.SET_NULL, related_name="+")

    class Meta:
        verbose_name = "AI settings"
        verbose_name_plural = "AI settings"

    @classmethod
    def load(cls) -> "AISettings":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    @property
    def prompt_fingerprint(self) -> str:
        """Short hash of the prompt in effect; part of the answer-cache key so prompt changes invalidate it."""
        from .prompts import DEFAULT_SYSTEM_PROMPT

        return hashlib.sha256((self.system_prompt or DEFAULT_SYSTEM_PROMPT).encode()).hexdigest()[:12]

    def clean(self):
        if not (self.threshold_high > self.threshold_medium > self.threshold_low):
            raise ValidationError("Thresholds must satisfy high > medium > low.")
        allowed = {"en", "sw"}
        if not isinstance(self.supported_languages, list) or not self.supported_languages \
                or not set(self.supported_languages) <= allowed:
            raise ValidationError({"supported_languages": 'Use a non-empty list drawn from ["en", "sw"].'})

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("AI settings cannot be deleted.")

    def __str__(self) -> str:
        return "AI settings"


class AIProviderLog(models.Model):
    """One row per provider call. Deliberately holds no message text or personal data."""

    provider = models.CharField(max_length=16)
    model = models.CharField(max_length=100, blank=True)
    ok = models.BooleanField()
    error_kind = models.CharField(max_length=32, blank=True)
    latency_ms = models.PositiveIntegerField(default=0)
    session_public_id = models.UUIDField(null=True, blank=True, help_text="Which conversation; no content is stored.")
    prompt_tokens = models.PositiveIntegerField(null=True, blank=True)
    completion_tokens = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["provider", "ok", "created_at"], name="ai_log_provider_idx")]


class AIResponseFlag(models.Model):
    """Student-reported AI hallucination or unsafe output for Moderator review."""

    class Category(models.TextChoices):
        HALLUCINATION = "HALLUCINATION", "Factual Error / Hallucination"
        UNSAFE = "UNSAFE", "Unsafe / Harmful Content"
        OFFENSIVE = "OFFENSIVE", "Inappropriate Tone"
        OTHER = "OTHER", "Other Issue"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending Review"
        CONFIRMED = "CONFIRMED", "Confirmed & Flagged"
        DISMISSED = "DISMISSED", "Dismissed"
        ESCALATED = "ESCALATED", "Escalated to Super Admin"

    message = models.ForeignKey(
        "conversations.ChatMessage",
        on_delete=models.CASCADE,
        related_name="ai_flags",
    )
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="filed_ai_flags",
    )
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.HALLUCINATION)
    details = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    moderator_notes = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviewed_ai_flags",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Flag #{self.id} [{self.category} - {self.status}]"
