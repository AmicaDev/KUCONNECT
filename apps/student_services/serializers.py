from rest_framework import serializers

from .models import (
    AcademicCalendarEvent,
    AcademicStanding,
    JourneyMilestone,
    StaffDirectoryEntry,
)


class JourneyMilestoneSerializer(serializers.ModelSerializer):
    class Meta:
        model = JourneyMilestone
        fields = [
            "id",
            "title",
            "category",
            "status",
            "due_date",
            "completed_at",
            "action_url",
            "order",
            "notes",
        ]
        read_only_fields = ["id", "completed_at"]


class AcademicStandingSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicStanding
        fields = [
            "status",
            "cgpa",
            "credit_units_completed",
            "tuition_cleared",
            "fees_balance",
            "fees_currency",
            "exam_permit_issued",
            "updated_at",
        ]
        read_only_fields = fields


class AcademicCalendarEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicCalendarEvent
        fields = [
            "id",
            "title",
            "category",
            "description",
            "start_date",
            "end_date",
            "academic_year",
            "semester",
            "is_major",
        ]


class StaffDirectorySerializer(serializers.ModelSerializer):
    class Meta:
        model = StaffDirectoryEntry
        fields = [
            "id",
            "name",
            "title",
            "department",
            "faculty",
            "email",
            "phone",
            "office_location",
            "office_hours",
            "bio",
        ]
