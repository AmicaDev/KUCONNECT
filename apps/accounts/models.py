from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.contrib.auth.models import UserManager as DjangoUserManager
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from . import roles


class UserManager(DjangoUserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("role", roles.SUPERADMIN)
        extra_fields.setdefault("email_verified", True)
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    """Custom user model. Profile editing and privacy settings arrive in Phase 17."""

    class Role(models.TextChoices):
        SUPERADMIN = roles.SUPERADMIN, "Super administrator"
        DEVELOPER = roles.DEVELOPER, "Developer"
        ADMIN = roles.ADMIN, "Administrator"
        KNOWLEDGE_ADMIN = roles.KNOWLEDGE_ADMIN, "Knowledge administrator"
        LECTURER = roles.LECTURER, "Lecturer"
        TEACHER = roles.TEACHER, "Teacher"
        STAFF = roles.STAFF, "Staff"
        MODERATOR = roles.MODERATOR, "Moderator"
        STUDENT = roles.STUDENT, "Student"
        OTHER = roles.OTHER, "Other"
        GUEST = roles.GUEST, "Guest"

    email = models.EmailField("email address", unique=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.STUDENT, db_index=True)
    email_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    REQUIRED_FIELDS = ["email"]

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    def has_role(self, *wanted: str) -> bool:
        return self.role in wanted

    @property
    def display_name(self) -> str:
        return self.get_full_name().strip() or self.username

    def __str__(self) -> str:
        return self.username


def mask_phone(phone: str) -> str:
    """Mask phone digits for group chats so peers cannot harvest raw numbers."""
    raw = (phone or "").strip()
    if not raw:
        return ""
    if len(raw) <= 4:
        return "*" * len(raw)
    prefix = raw[:4] if raw.startswith("+") else raw[:2]
    suffix = raw[-2:]
    return f"{prefix} *** *** {suffix}"


def mask_email(email: str) -> str:
    """Mask email local-part while preserving domain so peers cannot harvest raw emails."""
    raw = (email or "").strip()
    if not raw:
        return ""
    if "@" not in raw:
        return "***"
    local, domain = raw.rsplit("@", 1)
    if len(local) <= 1:
        masked_local = f"{local}***"
    elif len(local) == 2:
        masked_local = f"{local[0]}***"
    elif len(local) <= 4:
        masked_local = f"{local[0]}***{local[-1]}"
    else:
        masked_local = f"{local[:2]}***{local[-1]}"
    return f"{masked_local}@{domain.lower()}"


def is_internal_privileged_user(user) -> bool:
    """Return True for internal/privileged staff/admin accounts hidden from regular users."""
    if not user or not getattr(user, "is_authenticated", False):
        return False
    return bool(
        getattr(user, "is_superuser", False)
        or getattr(user, "is_staff", False)
        or getattr(user, "role", "") in roles.HIDDEN_INTERNAL_ROLES
    )


def internal_privileged_q(prefix: str = "") -> models.Q:
    """Build a Q filter matching internal/privileged accounts across optional relation prefixes."""
    return (
        models.Q(**{f"{prefix}role__in": roles.HIDDEN_INTERNAL_ROLES})
        | models.Q(**{f"{prefix}is_staff": True})
        | models.Q(**{f"{prefix}is_superuser": True})
    )


def exclude_internal_for_viewer(qs, viewer, prefix: str = ""):
    """Exclude internal/privileged accounts from QuerySets viewed by regular users."""
    if not is_internal_privileged_user(viewer):
        return qs.exclude(internal_privileged_q(prefix))
    return qs


class StudentProfile(models.Model):
    """Academic details. Values are self-declared until linked to a KU student system."""

    INSTITUTION_CHOICES = [
        ("UNIVERSITY", "University"),
        ("SECONDARY", "Secondary School"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="student_profile"
    )
    student_number = models.CharField(max_length=32, unique=True, null=True, blank=True)
    registration_type = models.CharField(
        max_length=20,
        choices=[
            ("STUDENT", "Student"),
            ("TEACHER", "Teacher"),
            ("LECTURER", "Lecturer"),
            ("OTHERS", "Others"),
        ],
        default="STUDENT",
    )
    institution_type = models.CharField(
        max_length=20,
        choices=INSTITUTION_CHOICES,
        default="UNIVERSITY",
        db_index=True,
    )
    education_level = models.CharField(max_length=60, blank=True)
    university = models.CharField(max_length=150, blank=True)
    department = models.CharField(max_length=150, blank=True)
    onboarding_completed = models.BooleanField(default=False)
    programme = models.CharField(max_length=120, blank=True)
    faculty = models.CharField(max_length=120, blank=True)
    year_of_study = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(8)]
    )
    semester = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(3)]
    )
    campus = models.CharField(max_length=120, blank=True)
    phone = models.CharField(max_length=32, blank=True)
    bio = models.TextField(max_length=500, blank=True)
    avatar_color = models.CharField(max_length=20, default="#12306b")
    avatar = models.ImageField(upload_to="avatars/%Y/%m/", null=True, blank=True)
    chat_background = models.ImageField(upload_to="chat_backgrounds/%Y/%m/", null=True, blank=True)
    muted_until = models.DateTimeField(null=True, blank=True)
    availability_status = models.CharField(
        max_length=20,
        choices=[
            ("ONLINE", "Online"),
            ("OFFLINE", "Offline"),
        ],
        default="OFFLINE",
    )
    last_seen = models.DateTimeField(null=True, blank=True, db_index=True)
    read_receipts_enabled = models.BooleanField(default=True)
    typing_indicators_enabled = models.BooleanField(default=True)
    preferences = models.JSONField(default=dict, blank=True)
    profile_visibility = models.CharField(
        max_length=20,
        choices=[("PUBLIC", "Public to all students"), ("CAMPUS_ONLY", "Campus only"), ("PRIVATE", "Private")],
        default="PUBLIC",
    )
    show_email = models.BooleanField(default=True)
    show_phone = models.BooleanField(default=False)
    allow_direct_messages = models.BooleanField(default=True)
    preferred_language = models.CharField(max_length=5, default="en")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"Profile of {self.user}"


class AuditLog(models.Model):
    """Append-only record of important changes. Never stores secrets."""

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="audit_entries",
    )
    action = models.CharField(max_length=64, db_index=True)
    object_type = models.CharField(max_length=64, blank=True)
    object_id = models.CharField(max_length=64, blank=True)
    previous = models.JSONField(default=dict, blank=True)
    new = models.JSONField(default=dict, blank=True)
    reason = models.CharField(max_length=255, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["object_type", "object_id"])]

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ValueError("Audit log entries are append-only and cannot be modified.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Audit log entries cannot be deleted.")


class BlockedUser(models.Model):
    """Stores user-level blocks for direct messaging and study groups."""

    blocker = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="blocking"
    )
    blocked = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="blocked_by"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("blocker", "blocked")
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.blocker} blocked {self.blocked}"


class UserContact(models.Model):
    """Saved and hidden contacts managed by each registered student."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_contacts"
    )
    contact_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_by_contacts"
    )
    nickname = models.CharField(max_length=120, blank=True)
    is_hidden = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("owner", "contact_user")
        ordering = ["-updated_at"]

    def __str__(self) -> str:
        return f"{self.owner.username} -> {self.contact_user.username}"


class Friendship(models.Model):
    """Stores student friend connections for quick peer chats."""

    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="friendships_sent"
    )
    addressee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="friendships_received"
    )
    status = models.CharField(
        max_length=16,
        choices=[("PENDING", "Pending"), ("ACCEPTED", "Accepted")],
        default="ACCEPTED",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("requester", "addressee")
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.requester.username} <-> {self.addressee.username} ({self.status})"
