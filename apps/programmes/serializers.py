from rest_framework import serializers

from .models import (
    AdmissionRequirement,
    Department,
    Faculty,
    Programme,
    TuitionFee,
)


class FacultySerializer(serializers.ModelSerializer):
    class Meta:
        model = Faculty
        fields = ["id", "name", "code", "dean_name", "description"]


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ["id", "name", "code", "head_name", "faculty"]


class AdmissionRequirementSerializer(serializers.ModelSerializer):
    class Meta:
        model = AdmissionRequirement
        fields = [
            "id",
            "entry_type",
            "min_principal_passes",
            "min_points",
            "essential_subjects",
            "relevant_subjects",
            "details",
        ]


class TuitionFeeSerializer(serializers.ModelSerializer):
    class Meta:
        model = TuitionFee
        fields = [
            "id",
            "student_category",
            "amount_per_semester",
            "functional_fees_per_year",
            "currency",
        ]


class ProgrammeListSerializer(serializers.ModelSerializer):
    faculty_name = serializers.CharField(source="faculty.name", read_only=True)
    faculty_code = serializers.CharField(source="faculty.code", read_only=True)

    class Meta:
        model = Programme
        fields = [
            "id",
            "code",
            "name",
            "award_level",
            "study_duration_years",
            "study_modes",
            "campuses",
            "faculty",
            "faculty_name",
            "faculty_code",
            "is_active",
        ]


class ProgrammeDetailSerializer(serializers.ModelSerializer):
    faculty_name = serializers.CharField(source="faculty.name", read_only=True)
    faculty_code = serializers.CharField(source="faculty.code", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True, allow_null=True)
    requirements = AdmissionRequirementSerializer(many=True, read_only=True)
    tuition_fees = TuitionFeeSerializer(many=True, read_only=True)

    class Meta:
        model = Programme
        fields = [
            "id",
            "code",
            "name",
            "award_level",
            "study_duration_years",
            "study_modes",
            "campuses",
            "description",
            "career_prospects",
            "faculty",
            "faculty_name",
            "faculty_code",
            "department",
            "department_name",
            "is_active",
            "requirements",
            "tuition_fees",
        ]


class EligibilityCheckSerializer(serializers.Serializer):
    entry_type = serializers.ChoiceField(
        choices=AdmissionRequirement.EntryType.choices,
        default=AdmissionRequirement.EntryType.DIRECT_ENTRY,
    )
    principal_passes = serializers.IntegerField(min_value=0, max_value=5, default=2)
    points = serializers.FloatField(min_value=0.0, max_value=25.0, required=False, default=0.0)
    subjects = serializers.ListField(
        child=serializers.CharField(max_length=60), required=False, default=list
    )
    award_level = serializers.ChoiceField(
        choices=Programme.AwardLevel.choices, required=False, allow_blank=True, default=""
    )
