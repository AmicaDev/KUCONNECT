import uuid

from django.conf import settings
from django.db import models


class Department(models.Model):
    """An office that handles enquiries, such as Finance or ICT."""

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.CharField(max_length=300, blank=True)
    email = models.EmailField(blank=True, help_text="Where new-ticket notices go. Leave blank to notify members.")
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "name"]

    def __str__(self) -> str:
        return self.name


class DepartmentMember(models.Model):
    """A staff member who works a department's tickets."""

    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="department_memberships")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["department", "user"], name="support_unique_member")]

    def __str__(self) -> str:
        return f"{self.user} in {self.department}"


class TicketCounter(models.Model):
    """One row per year; incremented under a lock so ticket numbers never repeat."""

    year = models.PositiveSmallIntegerField(unique=True)
    last_number = models.PositiveIntegerField(default=0)


class SupportTicket(models.Model):
    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        IN_PROGRESS = "IN_PROGRESS", "In progress"
        WAITING_FOR_STUDENT = "WAITING_FOR_STUDENT", "Waiting for student"
        RESOLVED = "RESOLVED", "Resolved"
        CLOSED = "CLOSED", "Closed"

    class Priority(models.TextChoices):
        LOW = "LOW", "Low"
        NORMAL = "NORMAL", "Normal"
        HIGH = "HIGH", "High"
        URGENT = "URGENT", "Urgent"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    number = models.CharField(max_length=20, unique=True, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="support_tickets")
    requester_name = models.CharField(max_length=120)
    requester_email = models.EmailField()
    student_number = models.CharField(max_length=32, blank=True, help_text="Entered by the requester; not verified.")
    subject = models.CharField(max_length=150)
    description = models.TextField()
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="tickets")
    priority = models.CharField(max_length=8, choices=Priority.choices, default=Priority.NORMAL)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="assigned_tickets")
    session = models.ForeignKey("conversations.ChatSession", null=True, blank=True, on_delete=models.SET_NULL,
                                related_name="tickets")
    include_conversation = models.BooleanField(default=False)
    conversation_excerpt = models.TextField(blank=True)
    ai_summary = models.TextField(blank=True, help_text="Staff-facing summary written by the system.")
    routing_source = models.CharField(max_length=8, blank=True, help_text="rules, ai, user or staff")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "department", "-created_at"], name="support_queue_idx"),
            models.Index(fields=["user", "-created_at"], name="support_user_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.number}: {self.subject[:50]}"


class TicketEvent(models.Model):
    class Kind(models.TextChoices):
        CREATED = "CREATED", "Created"
        STATUS = "STATUS", "Status changed"
        DEPARTMENT = "DEPARTMENT", "Department changed"
        PRIORITY = "PRIORITY", "Priority changed"
        ASSIGNED = "ASSIGNED", "Assigned"
        COMMENT = "COMMENT", "Comment"
        NOTE = "NOTE", "Internal note"

    ticket = models.ForeignKey(SupportTicket, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                              related_name="+")
    kind = models.CharField(max_length=12, choices=Kind.choices)
    body = models.TextField(blank=True)
    data = models.JSONField(default=dict, blank=True)
    internal = models.BooleanField(default=False, help_text="Hidden from the requester.")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        indexes = [models.Index(fields=["ticket", "id"], name="support_event_idx")]
