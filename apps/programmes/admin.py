from django.contrib import admin

from .models import (
    AdmissionRequirement,
    Department,
    Faculty,
    Programme,
    TuitionFee,
)


class AdmissionRequirementInline(admin.TabularInline):
    model = AdmissionRequirement
    extra = 1


class TuitionFeeInline(admin.TabularInline):
    model = TuitionFee
    extra = 1


@admin.register(Faculty)
class FacultyAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "dean_name")
    search_fields = ("name", "code")


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "faculty", "head_name")
    list_filter = ("faculty",)
    search_fields = ("name", "code")


@admin.register(Programme)
class ProgrammeAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "faculty", "award_level", "study_duration_years", "is_active")
    list_filter = ("faculty", "award_level", "is_active")
    search_fields = ("code", "name", "description")
    inlines = [AdmissionRequirementInline, TuitionFeeInline]


@admin.register(AdmissionRequirement)
class AdmissionRequirementAdmin(admin.ModelAdmin):
    list_display = ("programme", "entry_type", "min_principal_passes", "min_points")
    list_filter = ("entry_type",)
    search_fields = ("programme__code", "programme__name")


@admin.register(TuitionFee)
class TuitionFeeAdmin(admin.ModelAdmin):
    list_display = ("programme", "student_category", "currency", "amount_per_semester", "functional_fees_per_year")
    list_filter = ("student_category", "currency")
    search_fields = ("programme__code", "programme__name")
