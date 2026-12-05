from rest_framework import serializers

from .models import Course, CourseUnit, Department, Quiz, QuizAttempt, QuizQuestion


class DepartmentSerializer(serializers.ModelSerializer):
    created_by_username = serializers.CharField(source="created_by.username", read_only=True, default="")
    course_count = serializers.IntegerField(source="courses.count", read_only=True)

    class Meta:
        model = Department
        fields = (
            "id",
            "name",
            "university",
            "faculty",
            "description",
            "is_active",
            "course_count",
            "created_by_username",
            "created_at",
        )
        read_only_fields = ("id", "course_count", "created_by_username", "created_at")


class CourseUnitSerializer(serializers.ModelSerializer):
    course_code = serializers.CharField(source="course.code", read_only=True)
    course_name = serializers.CharField(source="course.name", read_only=True)
    department_id = serializers.IntegerField(source="course.department_id", read_only=True)
    department_name = serializers.CharField(source="course.department.name", read_only=True)

    class Meta:
        model = CourseUnit
        fields = (
            "id",
            "course",
            "course_code",
            "course_name",
            "department_id",
            "department_name",
            "code",
            "name",
            "year_of_study",
            "semester",
            "description",
            "is_active",
            "created_at",
        )
        read_only_fields = (
            "id",
            "course_code",
            "course_name",
            "department_id",
            "department_name",
            "created_at",
        )


class CourseSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    units = CourseUnitSerializer(many=True, read_only=True)
    enrolled_count = serializers.IntegerField(source="enrollments.count", read_only=True)

    class Meta:
        model = Course
        fields = (
            "id",
            "department",
            "department_name",
            "institution_type",
            "code",
            "name",
            "level",
            "description",
            "is_active",
            "enrolled_count",
            "units",
            "created_at",
        )
        read_only_fields = ("id", "department_name", "enrolled_count", "units", "created_at")


class QuizQuestionPublicSerializer(serializers.ModelSerializer):
    class Meta:
        model = QuizQuestion
        fields = ("id", "order", "question_text", "options")


class QuizListSerializer(serializers.ModelSerializer):
    question_count = serializers.IntegerField(source="questions.count", read_only=True)
    course_name = serializers.CharField(source="course.name", read_only=True, default="")
    course_unit_name = serializers.CharField(source="course_unit.name", read_only=True, default="")

    class Meta:
        model = Quiz
        fields = (
            "id",
            "title",
            "course_code",
            "department",
            "course",
            "course_name",
            "course_unit",
            "course_unit_name",
            "campus",
            "difficulty",
            "description",
            "time_limit_minutes",
            "is_ai_generated",
            "quiz_date",
            "scheduled_at",
            "closes_at",
            "results_released",
            "review_status",
            "question_count",
        )


class QuizDetailSerializer(QuizListSerializer):
    questions = QuizQuestionPublicSerializer(many=True, read_only=True)

    class Meta(QuizListSerializer.Meta):
        fields = QuizListSerializer.Meta.fields + ("questions",)


class QuizAttemptSerializer(serializers.ModelSerializer):
    quiz_title = serializers.CharField(source="quiz.title", read_only=True)
    course_code = serializers.CharField(source="quiz.course_code", read_only=True)
    department = serializers.CharField(source="quiz.department", read_only=True)
    is_ai_generated = serializers.BooleanField(source="quiz.is_ai_generated", read_only=True)
    username = serializers.CharField(source="user.username", read_only=True)
    display_name = serializers.CharField(source="user.display_name", read_only=True)
    percentage = serializers.SerializerMethodField()

    class Meta:
        model = QuizAttempt
        fields = (
            "id",
            "quiz",
            "quiz_title",
            "course_code",
            "department",
            "is_ai_generated",
            "username",
            "display_name",
            "campus",
            "score",
            "total",
            "percentage",
            "tab_switches",
            "duration_seconds",
            "proctor_status",
            "proctor_notes",
            "completed_at",
        )

    def get_percentage(self, obj):
        if not obj.total:
            return 0
        return round((obj.score / obj.total) * 100)
