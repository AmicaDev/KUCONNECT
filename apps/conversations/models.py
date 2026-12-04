import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class ChatSession(models.Model):
    """A conversation owned by a signed-in user or by a guest session."""

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE,
                             related_name="chat_sessions")
    guest_id = models.CharField(max_length=32, blank=True, db_index=True)
    title = models.CharField(max_length=120, blank=True)
    category = models.CharField(max_length=100, blank=True)
    language = models.CharField(max_length=2, default="en")
    is_deleted = models.BooleanField(default=False, db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="deleted_ai_sessions",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_message_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [models.Index(fields=["user", "-updated_at"], name="chat_session_user_idx")]
        constraints = [
            models.CheckConstraint(condition=Q(user__isnull=False) | ~Q(guest_id=""), name="chat_session_has_owner")
        ]

    def __str__(self) -> str:
        return self.title or f"Chat {self.public_id}"


class ChatMessage(models.Model):
    class Sender(models.TextChoices):
        USER = "USER", "User"
        ASSISTANT = "ASSISTANT", "Assistant"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    session = models.ForeignKey(ChatSession, on_delete=models.CASCADE, related_name="messages")
    sender = models.CharField(max_length=10, choices=Sender.choices)
    content = models.TextField()
    language = models.CharField(max_length=2, blank=True)
    intent = models.CharField(max_length=24, blank=True)
    band = models.CharField(max_length=12, blank=True, help_text="high, medium, low, very_low, or blank for non-answers")
    score = models.FloatField(null=True, blank=True, help_text="Internal support score; never shown to users.")
    grounded = models.BooleanField(default=False, help_text="True when the answer comes from verified records.")
    sources = models.JSONField(default=list, blank=True)
    topic = models.CharField(max_length=200, blank=True)
    provider = models.CharField(max_length=16, blank=True)
    escalation_offered = models.BooleanField(default=False)
    superseded = models.BooleanField(default=False)
    regenerated_from = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    meta = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        indexes = [models.Index(fields=["session", "id"], name="chat_msg_session_idx")]

    def __str__(self) -> str:
        return f"{self.sender} {self.pk}"


class Feedback(models.Model):
    """A person's rating of one assistant answer. Used for human review; it never trains a model."""

    class Rating(models.TextChoices):
        UP = "UP", "Helpful"
        DOWN = "DOWN", "Not helpful"

    class Reason(models.TextChoices):
        INCORRECT = "INCORRECT", "Incorrect"
        OUTDATED = "OUTDATED", "Outdated"
        INCOMPLETE = "INCOMPLETE", "Incomplete"
        NOT_RELEVANT = "NOT_RELEVANT", "Not relevant"
        NOT_UNDERSTOOD = "NOT_UNDERSTOOD", "Didn't understand"
        OTHER = "OTHER", "Other"

    message = models.ForeignKey(ChatMessage, on_delete=models.CASCADE, related_name="feedback")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE,
                             related_name="chat_feedback")
    guest_id = models.CharField(max_length=32, blank=True)
    rating = models.CharField(max_length=4, choices=Rating.choices)
    reason = models.CharField(max_length=16, choices=Reason.choices, blank=True)
    comment = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["rating", "reason", "-created_at"], name="chat_fb_rating_idx")]
        constraints = [
            models.UniqueConstraint(fields=["message", "user"], condition=Q(user__isnull=False),
                                    name="chat_fb_one_per_user"),
            models.UniqueConstraint(fields=["message", "guest_id"], condition=~Q(guest_id=""),
                                    name="chat_fb_one_per_guest"),
            models.CheckConstraint(condition=Q(user__isnull=False) | ~Q(guest_id=""), name="chat_fb_has_owner"),
            models.CheckConstraint(condition=Q(rating="UP") | ~Q(reason=""), name="chat_fb_down_needs_reason"),
        ]
