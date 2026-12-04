from django.contrib import admin

from .models import (
    AcademicCalendarEvent,
    AcademicStanding,
    JourneyMilestone,
    StaffDirectoryEntry,
)


@admin.register(JourneyMilestone)
class JourneyMilestoneAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "category", "status", "due_date", "order")
    list_filter = ("category", "status")
    search_fields = ("title", "user__email", "user__username")


@admin.register(AcademicStanding)
class AcademicStandingAdmin(admin.ModelAdmin):
    list_display = ("user", "status", "cgpa", "credit_units_completed", "tuition_cleared", "exam_permit_issued")
    list_filter = ("status", "tuition_cleared", "exam_permit_issued")
    search_fields = ("user__email", "user__username")


@admin.register(AcademicCalendarEvent)
class AcademicCalendarEventAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "start_date", "end_date", "academic_year", "semester", "is_major")
    list_filter = ("category", "academic_year", "semester", "is_major")
    search_fields = ("title", "description")


@admin.register(StaffDirectoryEntry)
class StaffDirectoryEntryAdmin(admin.ModelAdmin):
    list_display = ("name", "title", "department", "faculty", "email", "phone", "is_active")
    list_filter = ("department", "faculty", "is_active")
    search_fields = ("name", "title", "department", "email")
