from django.db import models


class Faculty(models.Model):
    name = models.CharField(max_length=150, unique=True)
    code = models.CharField(max_length=20, unique=True)
    dean_name = models.CharField(max_length=120, blank=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "Faculties"

    def __str__(self):
        return f"{self.name} ({self.code})"


class Department(models.Model):
    faculty = models.ForeignKey(Faculty, on_delete=models.CASCADE, related_name="departments")
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=20)
    head_name = models.CharField(max_length=120, blank=True)

    class Meta:
        ordering = ["name"]
        unique_together = ("faculty", "code")

    def __str__(self):
        return f"{self.name} - {self.faculty.code}"


class Programme(models.Model):
    class AwardLevel(models.TextChoices):
        CERTIFICATE = "CERTIFICATE", "Certificate"
        DIPLOMA = "DIPLOMA", "Diploma"
        BACHELOR = "BACHELOR", "Bachelor's Degree"
        POSTGRAD_DIPLOMA = "POSTGRAD_DIPLOMA", "Postgraduate Diploma"
        MASTER = "MASTER", "Master's Degree"
        PHD = "PHD", "Doctor of Philosophy (PhD)"

    faculty = models.ForeignKey(Faculty, on_delete=models.CASCADE, related_name="programmes")
    department = models.ForeignKey(
        Department, on_delete=models.SET_NULL, null=True, blank=True, related_name="programmes"
    )
    code = models.CharField(max_length=20, unique=True, db_index=True)
    name = models.CharField(max_length=200, db_index=True)
    award_level = models.CharField(max_length=30, choices=AwardLevel.choices, default=AwardLevel.BACHELOR)
    study_duration_years = models.DecimalField(max_digits=3, decimal_places=1, default=3.0)
    study_modes = models.CharField(max_length=100, default="Day, Evening, Weekend")
    campuses = models.CharField(max_length=200, default="Main Campus (Ggaba), Jinja, Luweero")
    description = models.TextField()
    career_prospects = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["award_level", "is_active"], name="prog_level_active_idx"),
        ]

    def __str__(self):
        return f"{self.name} ({self.code})"


class AdmissionRequirement(models.Model):
    class EntryType(models.TextChoices):
        DIRECT_ENTRY = "DIRECT_ENTRY", "Direct Entry (UACE / A-Level)"
        DIPLOMA_ENTRY = "DIPLOMA_ENTRY", "Diploma Entry Scheme"
        MATURE_AGE = "MATURE_AGE", "Mature Age Entry Scheme"
        INTERNATIONAL = "INTERNATIONAL", "International Qualifications"

    programme = models.ForeignKey(Programme, on_delete=models.CASCADE, related_name="requirements")
    entry_type = models.CharField(max_length=30, choices=EntryType.choices, default=EntryType.DIRECT_ENTRY)
    min_principal_passes = models.PositiveSmallIntegerField(default=2)
    min_points = models.DecimalField(max_digits=4, decimal_places=1, default=0.0)
    essential_subjects = models.JSONField(
        default=list, blank=True, help_text="Essential subjects e.g. ['Mathematics', 'Physics']"
    )
    relevant_subjects = models.JSONField(default=list, blank=True)
    details = models.TextField(blank=True)

    def __str__(self):
        return f"{self.programme.code} - {self.entry_type}"


class TuitionFee(models.Model):
    class StudentCategory(models.TextChoices):
        EAST_AFRICAN = "EAST_AFRICAN", "Ugandan & East African Community"
        INTERNATIONAL = "INTERNATIONAL", "International Students"

    programme = models.ForeignKey(Programme, on_delete=models.CASCADE, related_name="tuition_fees")
    student_category = models.CharField(
        max_length=30, choices=StudentCategory.choices, default=StudentCategory.EAST_AFRICAN
    )
    amount_per_semester = models.DecimalField(max_digits=12, decimal_places=2)
    functional_fees_per_year = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    currency = models.CharField(max_length=5, default="UGX")

    class Meta:
        unique_together = ("programme", "student_category")

    def __str__(self):
        return f"{self.programme.code} - {self.student_category}: {self.currency} {self.amount_per_semester}"
