from django.conf import settings
from django.db import models


class SiteConfig(models.Model):
    """Singleton platform configuration managed by Super Admin (Home slideshow + retention policy)."""

    hero_slideshow_enabled = models.BooleanField(default=False)
    hero_slide_interval_ms = models.PositiveIntegerField(default=5000)
    message_retention_days = models.PositiveIntegerField(default=365)
    marquee_text = models.CharField(max_length=260, blank=True, default="")
    marquee_active = models.BooleanField(default=False)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Site configuration"
        verbose_name_plural = "Site configuration"

    @classmethod
    def load(cls) -> "SiteConfig":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return "KU Connect Site Config"


class HomeSlide(models.Model):
    """Up to 6 active Home Page background images / slideshow frames configured by Super Admin."""

    order = models.PositiveSmallIntegerField(default=1)
    title = models.CharField(max_length=120, blank=True)
    caption = models.CharField(max_length=220, blank=True)
    image = models.ImageField(upload_to="home_slides/%Y/%m/", null=True, blank=True)
    image_url = models.URLField(blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="uploaded_home_slides",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self) -> str:
        return self.title or f"Slide #{self.order}"


class SystemFeedback(models.Model):
    """User review & feedback (<= 200 words) forwarded directly to the Developer workspace."""

    class Category(models.TextChoices):
        TECHNICAL = "TECHNICAL", "Technical"
        FUNCTIONALITY = "FUNCTIONALITY", "Functionality"
        USER_FRIENDLY = "USER_FRIENDLY", "User Friendly"

    class Status(models.TextChoices):
        NEW = "NEW", "New"
        REVIEWED = "REVIEWED", "Reviewed"
        RESOLVED = "RESOLVED", "Resolved"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="system_feedbacks",
    )
    category = models.CharField(max_length=24, choices=Category.choices, default=Category.TECHNICAL, db_index=True)
    message = models.TextField(max_length=2000)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.NEW, db_index=True)
    developer_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Feedback #{self.id} [{self.category}]"
