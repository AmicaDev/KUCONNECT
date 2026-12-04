from django.db import transaction
from django.db.models import Avg, Count, Max
from django.utils import timezone
from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts import audit
from apps.accounts.permissions import IsAdminRole
from apps.core.responses import ok

from .ai_generator import build_failure_explanation, generate_daily_quiz_for_unit, generate_daily_quizzes_all
from .models import Course, CourseUnit, Department, Quiz, QuizAttempt, QuizQuestion
from .serializers import (
    CourseSerializer,
    CourseUnitSerializer,
    DepartmentSerializer,
    QuizAttemptSerializer,
    QuizDetailSerializer,
    QuizListSerializer,
)


class QuizListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = QuizListSerializer

    def get_queryset(self):
        qs = (
            Quiz.objects.filter(is_active=True)
            .select_related("course", "course_unit")
            .prefetch_related("questions")
        )
        campus = (self.request.query_params.get("campus") or "").strip()
        if campus and campus.lower() != "all":
            qs = qs.filter(campus__in=[campus, "Kampala University"])
        department = (self.request.query_params.get("department") or "").strip()
        if department:
            qs = qs.filter(department__icontains=department)
        course_id = self.request.query_params.get("course_id")
        if course_id:
            qs = qs.filter(course_id=course_id)
        course_unit_id = self.request.query_params.get("course_unit_id")
        if course_unit_id:
            qs = qs.filter(course_unit_id=course_unit_id)
        daily = self.request.query_params.get("daily")
        if daily in ("1", "true", "True"):
            qs = qs.filter(is_ai_generated=True)
        return qs


class QuizDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = QuizDetailSerializer
    queryset = Quiz.objects.filter(is_active=True).prefetch_related("questions")


class QuizSubmitView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        quiz = generics.get_object_or_404(Quiz, pk=pk, is_active=True)
        submitted = request.data.get("answers") or {}
        campus = (request.data.get("campus") or quiz.campus or "Ggaba")[:60]

        questions = list(quiz.questions.all())
        if not questions:
            return Response({"success": False, "message": "This quiz has no questions yet."}, status=400)

        score = 0
        breakdown = []
        failed_count = 0
        for q in questions:
            chosen = submitted.get(str(q.id))
            if chosen is None:
                chosen = submitted.get(q.id)
            if isinstance(chosen, str) and chosen.isdigit():
                chosen = int(chosen)
            is_correct = isinstance(chosen, int) and chosen == q.correct_index
            options = q.options or []
            correct_text = options[q.correct_index] if 0 <= q.correct_index < len(options) else ""
            if is_correct:
                score += 1
                chosen_text = correct_text
                explanation = q.explanation or f"Correct! '{correct_text}' is the right answer."
            else:
                failed_count += 1
                failure_info = build_failure_explanation(q, chosen)
                chosen_text = failure_info["chosen_answer"]
                correct_text = failure_info["correct_answer"]
                explanation = failure_info["explanation"]

            breakdown.append(
                {
                    "question_id": q.id,
                    "chosen_index": chosen,
                    "correct_index": q.correct_index,
                    "chosen_answer": chosen_text,
                    "correct_answer": correct_text,
                    "is_correct": is_correct,
                    "explanation": explanation,
                }
            )

        percentage = round((score / len(questions)) * 100)
        passed = percentage >= 60
        ai_feedback = (
            "Excellent work! You mastered all questions in this quiz."
            if failed_count == 0
            else (
                f"KUCONNECT AI reviewed your {failed_count} missed question"
                f"{'s' if failed_count != 1 else ''}. Check the highlighted correct answers and explanations below."
            )
        )

        attempt = QuizAttempt.objects.create(
            user=request.user,
            quiz=quiz,
            campus=campus,
            score=score,
            total=len(questions),
            answers=submitted,
        )
        return ok(
            {
                "attempt": QuizAttemptSerializer(attempt).data,
                "score": score,
                "total": len(questions),
                "percentage": percentage,
                "passed": passed,
                "ai_feedback": ai_feedback,
                "breakdown": breakdown,
            },
            "Quiz graded successfully",
            status=201,
        )


class QuizMyAttemptsView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = QuizAttemptSerializer

    def get_queryset(self):
        return QuizAttempt.objects.filter(user=self.request.user).select_related("quiz")


class QuizCampusLeaderboardView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        rows = (
            QuizAttempt.objects.values("campus")
            .annotate(
                attempts=Count("id"),
                avg_score=Avg("score"),
                top_score=Max("score"),
            )
            .order_by("-attempts", "-avg_score")
        )
        return ok(list(rows))


class DepartmentListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = DepartmentSerializer
    pagination_class = None
    queryset = Department.objects.filter(is_active=True)


class AdminDepartmentView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        depts = Department.objects.select_related("created_by").all()
        return ok(DepartmentSerializer(depts, many=True).data)

    def post(self, request):
        name = (request.data.get("name") or "").strip()[:150]
        university = (request.data.get("university") or "Kampala University").strip()[:150]
        faculty = (request.data.get("faculty") or "").strip()[:150]
        description = (request.data.get("description") or "").strip()
        if not name:
            return Response({"success": False, "message": "Department name is required."}, status=400)
        if Department.objects.filter(name__iexact=name, university__iexact=university).exists():
            return Response({"success": False, "message": "This department already exists for that university."}, status=400)
        dept = Department.objects.create(
            name=name,
            university=university,
            faculty=faculty,
            description=description,
            created_by=request.user,
        )
        audit.record("admin.department_created", actor=request.user, obj=dept, new={"name": name, "university": university}, request=request)
        return ok(DepartmentSerializer(dept).data, "Department created", status=201)

    def delete(self, request, pk):
        dept = generics.get_object_or_404(Department, pk=pk)
        name = dept.name
        dept.delete()
        audit.record("admin.department_deleted", actor=request.user, previous={"name": name}, request=request)
        return ok(None, "Department deleted")


class AdminQuizListCreateView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        quizzes = Quiz.objects.prefetch_related("questions").all()
        return ok(QuizDetailSerializer(quizzes, many=True).data)

    def post(self, request):
        title = (request.data.get("title") or "").strip()[:180]
        course_code = (request.data.get("course_code") or "").strip()[:32]
        department = (request.data.get("department") or "Computer Science and Information Technology").strip()[:120]
        campus = (request.data.get("campus") or "Ggaba").strip()[:60]
        difficulty = (request.data.get("difficulty") or "INTERMEDIATE").strip().upper()
        if difficulty not in ("BEGINNER", "INTERMEDIATE", "ADVANCED"):
            difficulty = "INTERMEDIATE"
        description = (request.data.get("description") or "").strip()
        try:
            time_limit = max(5, min(180, int(request.data.get("time_limit_minutes") or 15)))
        except (TypeError, ValueError):
            time_limit = 15
        questions_data = request.data.get("questions") or []
        if not title or not course_code:
            return Response({"success": False, "message": "Title and course code are required."}, status=400)
        if not isinstance(questions_data, list) or len(questions_data) == 0:
            return Response({"success": False, "message": "Add at least one quiz question."}, status=400)

        with transaction.atomic():
            quiz = Quiz.objects.create(
                title=title,
                course_code=course_code,
                department=department,
                campus=campus,
                difficulty=difficulty,
                description=description,
                time_limit_minutes=time_limit,
                is_active=True,
            )
            for idx, q in enumerate(questions_data, start=1):
                q_text = (q.get("question_text") or "").strip()
                options = [str(o).strip() for o in (q.get("options") or []) if str(o).strip()]
                if not q_text or len(options) < 2:
                    continue
                correct_idx = int(q.get("correct_index") or 0)
                if correct_idx < 0 or correct_idx >= len(options):
                    correct_idx = 0
                QuizQuestion.objects.create(
                    quiz=quiz,
                    order=idx,
                    question_text=q_text,
                    options=options,
                    correct_index=correct_idx,
                    explanation=(q.get("explanation") or "").strip(),
                )
            if quiz.questions.count() == 0:
                raise ValueError("No valid questions provided")

        audit.record("admin.quiz_created", actor=request.user, obj=quiz, new={"title": quiz.title, "course_code": quiz.course_code}, request=request)
        return ok(QuizDetailSerializer(quiz).data, "Quiz created successfully", status=201)


class AdminQuizDetailView(APIView):
    permission_classes = [IsAdminRole]

    def patch(self, request, pk):
        quiz = generics.get_object_or_404(Quiz, pk=pk)
        for field in ("title", "course_code", "department", "campus", "difficulty", "description", "is_active"):
            if field in request.data:
                setattr(quiz, field, request.data[field])
        quiz.save()
        return ok(QuizDetailSerializer(quiz).data, "Quiz updated")

    def delete(self, request, pk):
        quiz = generics.get_object_or_404(Quiz, pk=pk)
        title = quiz.title
        quiz.delete()
        audit.record("admin.quiz_deleted", actor=request.user, previous={"title": title}, request=request)
        return ok(None, "Quiz deleted")


class QuizCatalogView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        departments = Department.objects.filter(is_active=True)
        courses = Course.objects.filter(is_active=True).select_related("department").prefetch_related("units")
        units = CourseUnit.objects.filter(is_active=True).select_related("course", "course__department")
        return ok(
            {
                "departments": DepartmentSerializer(departments, many=True).data,
                "courses": CourseSerializer(courses, many=True).data,
                "units": CourseUnitSerializer(units, many=True).data,
            }
        )


class GenerateDailyQuizView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        unit_id = request.data.get("course_unit_id")
        profile = getattr(request.user, "student_profile", None)
        campus = (request.data.get("campus") or (profile.campus if profile else "") or "Kampala University")[:60]
        if unit_id:
            unit = generics.get_object_or_404(CourseUnit, pk=unit_id, is_active=True)
            quiz, created = generate_daily_quiz_for_unit(unit, campus=campus)
            return ok(
                {
                    "quiz": QuizDetailSerializer(quiz).data,
                    "created": created,
                },
                "Daily AI 5-question quiz ready" if created else "Today's AI 5-question quiz loaded",
                status=201 if created else 200,
            )

        department_id = request.data.get("department_id")
        course_id = request.data.get("course_id")
        summary = generate_daily_quizzes_all(
            campus=campus,
            department_id=department_id,
            course_id=course_id,
        )
        return ok(
            {
                "date": summary["date"],
                "created": summary["created"],
                "existing": summary["existing"],
                "quizzes": QuizListSerializer(summary["quizzes"], many=True).data,
            },
            f"Daily AI quizzes ready ({summary['created']} generated, {summary['existing']} existing)",
            status=201 if summary["created"] else 200,
        )


class AdminCourseView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        courses = Course.objects.select_related("department").prefetch_related("units").all()
        return ok(CourseSerializer(courses, many=True).data)

    def post(self, request):
        department_id = request.data.get("department_id") or request.data.get("department")
        dept = generics.get_object_or_404(Department, pk=department_id)
        code = (request.data.get("code") or "").strip().upper()[:32]
        name = (request.data.get("name") or "").strip()[:150]
        level = (request.data.get("level") or "Undergraduate").strip()[:60]
        description = (request.data.get("description") or "").strip()
        if not code or not name:
            return Response({"success": False, "message": "Course code and name are required."}, status=400)
        if Course.objects.filter(department=dept, code__iexact=code).exists():
            return Response({"success": False, "message": "Course code already exists in this department."}, status=400)
        course = Course.objects.create(
            department=dept,
            code=code,
            name=name,
            level=level,
            description=description,
        )
        audit.record("admin.course_created", actor=request.user, obj=course, new={"code": code, "name": name}, request=request)
        return ok(CourseSerializer(course).data, "Course created", status=201)

    def delete(self, request, pk):
        course = generics.get_object_or_404(Course, pk=pk)
        code = course.code
        course.delete()
        audit.record("admin.course_deleted", actor=request.user, previous={"code": code}, request=request)
        return ok(None, "Course deleted")


class AdminCourseUnitView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        units = CourseUnit.objects.select_related("course", "course__department").all()
        return ok(CourseUnitSerializer(units, many=True).data)

    def post(self, request):
        course_id = request.data.get("course_id") or request.data.get("course")
        course = generics.get_object_or_404(Course, pk=course_id)
        code = (request.data.get("code") or "").strip().upper()[:32]
        name = (request.data.get("name") or "").strip()[:150]
        description = (request.data.get("description") or "").strip()
        try:
            year_of_study = max(1, min(6, int(request.data.get("year_of_study") or 1)))
        except (TypeError, ValueError):
            year_of_study = 1
        try:
            semester = max(1, min(3, int(request.data.get("semester") or 1)))
        except (TypeError, ValueError):
            semester = 1
        if not code or not name:
            return Response({"success": False, "message": "Course unit code and name are required."}, status=400)
        if CourseUnit.objects.filter(course=course, code__iexact=code).exists():
            return Response({"success": False, "message": "Course unit code already exists in this course."}, status=400)
        unit = CourseUnit.objects.create(
            course=course,
            code=code,
            name=name,
            year_of_study=year_of_study,
            semester=semester,
            description=description,
        )
        audit.record("admin.course_unit_created", actor=request.user, obj=unit, new={"code": code, "name": name}, request=request)
        return ok(CourseUnitSerializer(unit).data, "Course unit created", status=201)

    def delete(self, request, pk):
        unit = generics.get_object_or_404(CourseUnit, pk=pk)
        code = unit.code
        unit.delete()
        audit.record("admin.course_unit_deleted", actor=request.user, previous={"code": code}, request=request)
        return ok(None, "Course unit deleted")


class AdminGenerateDailyQuizzesView(APIView):
    permission_classes = [IsAdminRole]

    def post(self, request):
        department_id = request.data.get("department_id") or None
        course_id = request.data.get("course_id") or None
        campus = (request.data.get("campus") or "Kampala University")[:60]
        summary = generate_daily_quizzes_all(
            campus=campus,
            department_id=department_id,
            course_id=course_id,
        )
        audit.record(
            "admin.daily_quizzes_generated",
            actor=request.user,
            new={"date": summary["date"], "created": summary["created"], "total_units": summary["total_units"]},
            request=request,
        )
        return ok(
            {
                "date": summary["date"],
                "total_units": summary["total_units"],
                "created": summary["created"],
                "existing": summary["existing"],
                "quizzes": QuizListSerializer(summary["quizzes"], many=True).data,
            },
            f"Generated {summary['created']} daily 5-question quizzes ({summary['existing']} already existed)",
            status=201 if summary["created"] else 200,
        )


class AdminQuizActivityView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        today = timezone.localdate()
        attempts_qs = QuizAttempt.objects.select_related("user", "quiz").order_by("-completed_at")
        campus_filter = (request.query_params.get("campus") or "").strip()
        if campus_filter and campus_filter.lower() != "all":
            attempts_qs = attempts_qs.filter(campus__iexact=campus_filter)

        all_attempts = list(attempts_qs[:100])
        total_attempts = attempts_qs.count()
        passed_count = 0
        pct_sum = 0
        for a in all_attempts:
            pct = round((a.score / a.total) * 100) if a.total else 0
            pct_sum += pct
            if pct >= 60:
                passed_count += 1
        avg_percentage = round(pct_sum / len(all_attempts)) if all_attempts else 0
        pass_rate = round((passed_count / len(all_attempts)) * 100) if all_attempts else 0

        campus_rows = list(
            QuizAttempt.objects.values("campus")
            .annotate(attempts=Count("id"), avg_score=Avg("score"), top_score=Max("score"))
            .order_by("-attempts", "-avg_score")
        )
        quiz_rows = list(
            QuizAttempt.objects.values(
                "quiz__id",
                "quiz__course_code",
                "quiz__title",
                "quiz__department",
                "quiz__is_ai_generated",
            )
            .annotate(attempts=Count("id"), avg_score=Avg("score"))
            .order_by("-attempts")[:25]
        )

        return ok(
            {
                "summary": {
                    "total_attempts": total_attempts,
                    "avg_percentage": avg_percentage,
                    "pass_rate": pass_rate,
                    "total_quizzes": Quiz.objects.filter(is_active=True).count(),
                    "ai_daily_quizzes_today": Quiz.objects.filter(is_ai_generated=True, quiz_date=today).count(),
                    "departments_count": Department.objects.filter(is_active=True).count(),
                    "courses_count": Course.objects.filter(is_active=True).count(),
                    "units_count": CourseUnit.objects.filter(is_active=True).count(),
                },
                "campus_breakdown": campus_rows,
                "quiz_breakdown": quiz_rows,
                "recent_attempts": QuizAttemptSerializer(all_attempts[:50], many=True).data,
            }
        )
