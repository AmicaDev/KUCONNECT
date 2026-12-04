from django.conf import settings
from django.db import models


class Announcement(models.Model):
    class Audience(models.TextChoices):
        ALL = "ALL", "All University"
        STUDENTS = "STUDENTS", "Students Only"
        STAFF = "STAFF", "Staff Only"
        CAMPUS = "CAMPUS", "Specific Campus"

    class Priority(models.TextChoices):
        NORMAL = "NORMAL", "Normal"
        URGENT = "URGENT", "Urgent Alert"

    title = models.CharField(max_length=200)
    body = models.TextField()
    audience = models.CharField(max_length=20, choices=Audience.choices, default=Audience.ALL)
    campus = models.CharField(max_length=64, blank=True, help_text="e.g. Ggaba Main, Jinja, Luweero")
    priority = models.CharField(max_length=20, choices=Priority.choices, default=Priority.NORMAL)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="announcements"
    )
    is_active = models.BooleanField(default=True)
    published_at = models.DateTimeField(auto_now_add=True, db_index=True)
    expires_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-priority", "-published_at"]
        indexes = [
            models.Index(fields=["is_active", "audience", "published_at"], name="ann_active_aud_idx"),
        ]

    def __str__(self):
        return self.title


class Notification(models.Model):
    class Category(models.TextChoices):
        ANNOUNCEMENT = "ANNOUNCEMENT", "Announcement"
        TICKET = "TICKET", "Support Ticket"
        ACADEMIC = "ACADEMIC", "Academic Notice"
        SOCIAL = "SOCIAL", "Social"
        SYSTEM = "SYSTEM", "System"
        SYSTEM_UPGRADE = "SYSTEM_UPGRADE", "System Upgrade / Update"
        SYSTEM_BACKUP = "SYSTEM_BACKUP", "System Backup"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.SYSTEM)
    title = models.CharField(max_length=150)
    message = models.TextField()
    link = models.CharField(max_length=255, blank=True, help_text="Destination page URL e.g. /support?t=KU-123")
    is_read = models.BooleanField(default=False, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "is_read", "created_at"], name="notif_user_unread_idx"),
        ]

    def __str__(self):
        return f"{self.recipient_id} - {self.title}"


class WhatsNewRelease(models.Model):
    version = models.CharField(max_length=32, unique=True)
    title = models.CharField(max_length=150)
    summary = models.TextField()
    highlights = models.JSONField(default=list, help_text="List of feature highlight objects")
    released_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-released_at"]

    def __str__(self):
        return f"{self.version} - {self.title}"
