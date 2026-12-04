from django.conf import settings
from django.db import models
from django.utils.text import slugify


class StudyGroup(models.Model):
    class MaxTier(models.IntegerChoices):
        TIER_20 = 20, "20 Members (Small Cohort)"
        TIER_40 = 40, "40 Members (Standard Class Group)"
        TIER_60 = 60, "60 Members (Faculty / Course Group)"

    name = models.CharField(max_length=150)
    slug = models.SlugField(max_length=160, unique=True, blank=True)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=100, default="General Studies")
    max_members = models.PositiveSmallIntegerField(choices=MaxTier.choices, default=MaxTier.TIER_40)
    is_private = models.BooleanField(default=False)
    creator = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="created_groups"
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name) or "group"
            slug = base
            counter = 1
            while StudyGroup.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.memberships.count()}/{self.max_members})"


class GroupMembership(models.Model):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Group Administrator"
        MODERATOR = "MODERATOR", "Group Moderator"
        MEMBER = "MEMBER", "Member"

    group = models.ForeignKey(StudyGroup, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="study_group_memberships"
    )
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.MEMBER)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("group", "user")

    def __str__(self):
        return f"{self.user.username} in {self.group.name} [{self.role}]"


class GroupPost(models.Model):
    group = models.ForeignKey(StudyGroup, on_delete=models.CASCADE, related_name="posts")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="group_posts"
    )
    content = models.TextField(max_length=4000)
    is_ai_response = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["group", "created_at"], name="group_post_created_idx"),
        ]

    def __str__(self):
        return f"{self.author.username} on {self.group.name}: {self.content[:30]}"


class ModerationReport(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending Review"
        INVESTIGATING = "INVESTIGATING", "Investigating"
        RESOLVED = "RESOLVED", "Action Taken / Resolved"
        DISMISSED = "DISMISSED", "Dismissed / No Violation"

    class Reason(models.TextChoices):
        HARASSMENT = "HARASSMENT", "Harassment or Bullying"
        SPAM = "SPAM", "Spam or Commercial Promotion"
        INAPPROPRIATE = "INAPPROPRIATE", "Inappropriate / Offensive Content"
        HATE_SPEECH = "HATE_SPEECH", "Hate Speech or Discrimination"
        ACADEMIC = "ACADEMIC", "Academic Dishonesty / Cheating"
        OTHER = "OTHER", "Other University Policy Violation"

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reports_filed"
    )
    reported_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="reports_received"
    )
    target_type = models.CharField(max_length=50, default="POST")
    target_id = models.CharField(max_length=100)
    reason = models.CharField(max_length=30, choices=Reason.choices, default=Reason.OTHER)
    details = models.TextField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    moderator_notes = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="moderated_reports"
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "-created_at"], name="mod_status_created_idx"),
        ]

    def __str__(self):
        return f"Report #{self.id} [{self.reason}] - {self.status}"
