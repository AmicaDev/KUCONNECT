from django.conf import settings
from django.db import models


class JourneyMilestone(models.Model):
    class Category(models.TextChoices):
        ADMISSION = "ADMISSION", "Admissions & Entry"
        REGISTRATION = "REGISTRATION", "Semester Registration"
        TUITION = "TUITION", "Tuition & Fees Clearance"
        PERMIT = "PERMIT", "Exam Permits"
        GRADUATION = "GRADUATION", "Clearance & Graduation"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        COMPLETED = "COMPLETED", "Completed"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="journey_milestones"
    )
    title = models.CharField(max_length=150)
    category = models.CharField(max_length=30, choices=Category.choices, default=Category.REGISTRATION)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    due_date = models.DateField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    action_url = models.CharField(max_length=255, blank=True)
    order = models.PositiveSmallIntegerField(default=0)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["order", "due_date", "id"]
        indexes = [
            models.Index(fields=["user", "status", "category"], name="journey_user_stat_idx"),
        ]

    def __str__(self):
        return f"{self.user_id}: {self.title} ({self.status})"


class AcademicStanding(models.Model):
    class Status(models.TextChoices):
        NORMAL = "NORMAL", "Normal Progress"
        PROBATION = "PROBATION", "Academic Warning / Probation"
        CLEARED = "CLEARED", "Cleared for Graduation"
        COMPLETED = "COMPLETED", "Completed Programme"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="academic_standing"
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NORMAL)
    cgpa = models.DecimalField(max_digits=3, decimal_places=2, null=True, blank=True)
    credit_units_completed = models.PositiveIntegerField(default=0)
    tuition_cleared = models.BooleanField(default=False)
    fees_balance = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    fees_currency = models.CharField(max_length=5, default="UGX")
    exam_permit_issued = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user_id}: {self.status}"


class AcademicCalendarEvent(models.Model):
    class Category(models.TextChoices):
        SEMESTER = "SEMESTER", "Semester Timeline"
        EXAMS = "EXAMS", "Examinations"
        REGISTRATION = "REGISTRATION", "Registration & Enrollment"
        DEADLINE = "DEADLINE", "Academic Deadline"
        HOLIDAY = "HOLIDAY", "Public / University Holiday"
        CEREMONY = "CEREMONY", "Graduation & Ceremonies"

    title = models.CharField(max_length=200)
    category = models.CharField(max_length=30, choices=Category.choices, default=Category.SEMESTER)
    description = models.TextField(blank=True)
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    academic_year = models.CharField(max_length=20, default="2024/2025")
    semester = models.CharField(max_length=20, default="Semester 1")
    is_major = models.BooleanField(default=False)

    class Meta:
        ordering = ["start_date", "id"]
        indexes = [
            models.Index(fields=["start_date", "category"], name="cal_start_cat_idx"),
        ]

    def __str__(self):
        return f"{self.title} ({self.start_date})"


class StaffDirectoryEntry(models.Model):
    name = models.CharField(max_length=150)
    title = models.CharField(max_length=150)
    department = models.CharField(max_length=150)
    faculty = models.CharField(max_length=150, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=50, blank=True)
    office_location = models.CharField(max_length=120, blank=True)
    office_hours = models.CharField(max_length=150, blank=True)
    bio = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "name"]
        indexes = [
            models.Index(fields=["department", "is_active"], name="staff_dept_active_idx"),
        ]

    def __str__(self):
        return f"{self.name} - {self.title} ({self.department})"

