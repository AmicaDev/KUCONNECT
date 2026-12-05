from django.conf import settings
from django.db import models


class Department(models.Model):
    name = models.CharField(max_length=150)
    university = models.CharField(max_length=150, default="Kampala University")
    faculty = models.CharField(max_length=150, blank=True)
    description = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_departments",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("name", "university")
        ordering = ["university", "name"]

    def __str__(self):
        return f"{self.name} ({self.university})"


class Course(models.Model):
    INSTITUTION_CHOICES = [
        ("UNIVERSITY", "University"),
        ("SECONDARY", "Secondary School"),
    ]

    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name="courses")
    code = models.CharField(max_length=32, db_index=True)
    name = models.CharField(max_length=150)
    institution_type = models.CharField(
        max_length=20,
        choices=INSTITUTION_CHOICES,
        default="UNIVERSITY",
        db_index=True,
    )
    level = models.CharField(max_length=60, default="Undergraduate")
    description = models.TextField(blank=True)
    instructors = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name="assigned_courses",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("department", "code")
        ordering = ["department__name", "code", "name"]

    def __str__(self):
        return f"{self.code} - {self.name}"


class CourseEnrollment(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        DROPPED = "DROPPED", "Dropped"

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="enrollments")
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="course_enrollments"
    )
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="managed_enrollments",
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    enrolled_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("course", "student")
        ordering = ["-enrolled_at"]

    def __str__(self):
        return f"{self.student.username} -> {self.course.code} [{self.status}]"


class CourseUnit(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="units")
    code = models.CharField(max_length=32, db_index=True)
    name = models.CharField(max_length=150)
    year_of_study = models.PositiveSmallIntegerField(default=1)
    semester = models.PositiveSmallIntegerField(default=1)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("course", "code")
        ordering = ["course__code", "year_of_study", "code"]

    def __str__(self):
        return f"{self.code}: {self.name}"


class Quiz(models.Model):
    CAMPUS_CHOICES = [
        ("Kampala University", "Kampala University (All Campuses)"),
        ("Ggaba", "Ggaba Main Campus"),
        ("Luwero", "Luwero Campus"),
        ("Jinja", "Jinja Campus"),
        ("Masaka", "Masaka Campus"),
        ("Mutundwe", "Mutundwe Campus"),
    ]
    DIFFICULTY_CHOICES = [
        ("BEGINNER", "Beginner"),
        ("INTERMEDIATE", "Intermediate"),
        ("ADVANCED", "Advanced"),
    ]

    title = models.CharField(max_length=180)
    course_code = models.CharField(max_length=32, db_index=True)
    department = models.CharField(max_length=120, default="Computer Science")
    course = models.ForeignKey(Course, null=True, blank=True, on_delete=models.SET_NULL, related_name="quizzes")
    course_unit = models.ForeignKey(CourseUnit, null=True, blank=True, on_delete=models.SET_NULL, related_name="quizzes")
    campus = models.CharField(max_length=60, choices=CAMPUS_CHOICES, default="Ggaba")
    difficulty = models.CharField(max_length=20, choices=DIFFICULTY_CHOICES, default="INTERMEDIATE")
    description = models.TextField(blank=True)
    time_limit_minutes = models.PositiveSmallIntegerField(default=15)
    is_ai_generated = models.BooleanField(default=False, db_index=True)
    quiz_date = models.DateField(null=True, blank=True, db_index=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_quizzes",
    )
    scheduled_at = models.DateTimeField(null=True, blank=True)
    closes_at = models.DateTimeField(null=True, blank=True)
    results_released = models.BooleanField(default=True)
    review_status = models.CharField(
        max_length=20,
        choices=[
            ("APPROVED", "Approved"),
            ("PENDING_REVIEW", "Pending Knowledge Review"),
            ("REJECTED", "Rejected"),
        ],
        default="APPROVED",
        db_index=True,
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-quiz_date", "course_code", "title"]
        verbose_name_plural = "quizzes"

    def __str__(self):
        return f"{self.course_code}: {self.title} ({self.campus})"


class QuizQuestion(models.Model):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="questions")
    order = models.PositiveSmallIntegerField(default=1)
    question_text = models.TextField()
    options = models.JSONField(default=list)
    correct_index = models.PositiveSmallIntegerField(default=0)
    explanation = models.TextField(blank=True)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return f"Q{self.order} ({self.quiz.course_code})"


class QuizAttempt(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="quiz_attempts")
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="attempts")
    campus = models.CharField(max_length=60, default="Ggaba")
    score = models.PositiveSmallIntegerField(default=0)
    total = models.PositiveSmallIntegerField(default=0)
    answers = models.JSONField(default=dict)
    tab_switches = models.PositiveSmallIntegerField(default=0)
    duration_seconds = models.PositiveIntegerField(default=0)
    proctor_status = models.CharField(
        max_length=20,
        choices=[
            ("CLEAN", "Clean"),
            ("ALERT", "Proctor Alert"),
            ("FLAGGED", "Flagged Violation"),
            ("CLEARED", "Cleared by Moderator"),
            ("ESCALATED", "Escalated to Super Admin"),
        ],
        default="CLEAN",
        db_index=True,
    )
    proctor_notes = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviewed_quiz_attempts",
    )
    completed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-completed_at"]

    def __str__(self):
        return f"{self.user.username} - {self.quiz.course_code} ({self.score}/{self.total})"
