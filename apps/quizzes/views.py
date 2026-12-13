from django.db import transaction
from django.db.models import Avg, Count, Max
from django.utils import timezone
from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts import audit, roles
from apps.accounts.permissions import IsAdminRole, IsKnowledgeManager, IsModeratorRole, IsTeachingStaff
from apps.core.responses import ok

from .ai_generator import build_failure_explanation, generate_daily_quiz_for_unit, generate_daily_quizzes_all
from .models import Course, CourseEnrollment, CourseUnit, Department, Quiz, QuizAttempt, QuizQuestion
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
            Quiz.objects.filter(is_active=True, review_status="APPROVED")
            .select_related("course", "course_unit")
            .prefetch_related("questions")
        )
        inst_type = (self.request.query_params.get("institution_type") or "").strip().upper()
        if inst_type in ("UNIVERSITY", "SECONDARY"):
            qs = qs.filter(course__institution_type=inst_type)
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

        try:
            tab_switches = max(0, int(request.data.get("tab_switches") or 0))
        except (TypeError, ValueError):
            tab_switches = 0
        try:
            duration_seconds = max(0, int(request.data.get("duration_seconds") or 0))
        except (TypeError, ValueError):
            duration_seconds = 0

        proctor_status = "CLEAN"
        proctor_notes = ""
        if tab_switches >= 2:
            proctor_status = "ALERT"
            proctor_notes = f"Recorded {tab_switches} tab/window switches during quiz."
        elif 0 < duration_seconds < max(3, len(questions) * 2):
            proctor_status = "ALERT"
            proctor_notes = f"Rapid submission in {duration_seconds}s for {len(questions)} questions."

        attempt = QuizAttempt.objects.create(
            user=request.user,
            quiz=quiz,
            campus=campus,
            score=score,
            total=len(questions),
            answers=submitted,
            tab_switches=tab_switches,
            duration_seconds=duration_seconds,
            proctor_status=proctor_status,
            proctor_notes=proctor_notes,
        )
        if not quiz.results_released:
            return ok(
                {
                    "attempt": QuizAttemptSerializer(attempt).data,
                    "results_pending": True,
                    "score": None,
                    "total": len(questions),
                    "percentage": None,
                    "passed": None,
                    "ai_feedback": "Your submission has been recorded. Your lecturer/teacher will release detailed scores and explanations shortly.",
                    "breakdown": [],
                },
                "Quiz submitted (results pending instructor release)",
                status=201,
            )
        return ok(
            {
                "attempt": QuizAttemptSerializer(attempt).data,
                "results_pending": False,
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
        try:
            from apps.messaging.views import publish_system_friend_post

            publish_system_friend_post(
                request.user,
                "QUIZ_ALERT",
                f"New Quiz: {quiz.title}",
                f"{quiz.course_code} ({quiz.department}) — {quiz.difficulty.title()} · {quiz.time_limit_minutes} mins",
            )
        except Exception:  # noqa: BLE001
            pass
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
        inst_type = (request.query_params.get("institution_type") or "").strip().upper()
        departments = Department.objects.filter(is_active=True)
        courses = Course.objects.filter(is_active=True).select_related("department").prefetch_related("units")
        units = CourseUnit.objects.filter(is_active=True).select_related("course", "course__department")
        if inst_type in ("UNIVERSITY", "SECONDARY"):
            courses = courses.filter(institution_type=inst_type)
            units = units.filter(course__institution_type=inst_type)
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
        if summary["created"] > 0:
            try:
                from apps.messaging.views import publish_system_friend_post

                publish_system_friend_post(
                    request.user,
                    "QUIZ_ALERT",
                    f"Daily Quizzes Ready ({summary['created']} new)",
                    f"New daily practice quizzes are live across {campus} for {summary['date']}.",
                )
            except Exception:  # noqa: BLE001
                pass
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


def _staff_courses_qs(user, inst_type=""):
    qs = Course.objects.select_related("department").prefetch_related("units").filter(is_active=True)
    if user.role not in roles.ADMIN_ROLES:
        qs = qs.filter(instructors=user)
    if inst_type in ("UNIVERSITY", "SECONDARY"):
        qs = qs.filter(institution_type=inst_type)
    return qs


def _check_course_instructor(user, course):
    if user.role in roles.ADMIN_ROLES:
        return True
    return course.instructors.filter(id=user.id).exists()


class KnowledgeQuestionBankReviewView(APIView):
    permission_classes = [IsKnowledgeManager]

    def get(self, request):
        qs = Quiz.objects.filter(is_ai_generated=True).select_related("course", "created_by").prefetch_related("questions").order_by("-created_at")[:60]
        return ok(QuizDetailSerializer(qs, many=True).data)

    def patch(self, request, pk):
        quiz = generics.get_object_or_404(Quiz, pk=pk)
        next_status = (request.data.get("review_status") or "APPROVED").strip().upper()
        if next_status not in ("APPROVED", "PENDING_REVIEW", "REJECTED"):
            return Response({"success": False, "message": "Invalid review_status."}, status=400)
        quiz.review_status = next_status
        quiz.is_active = next_status != "REJECTED"
        quiz.save(update_fields=["review_status", "is_active"])
        audit.record("knowledge.quiz_bank_reviewed", actor=request.user, obj=quiz, new={"review_status": next_status}, request=request)
        return ok(QuizListSerializer(quiz).data, f"Question bank marked {next_status}")


class StaffCourseManageView(APIView):
    permission_classes = [IsTeachingStaff]

    def get(self, request):
        inst_type = (request.query_params.get("institution_type") or "").strip().upper()
        return ok(CourseSerializer(_staff_courses_qs(request.user, inst_type), many=True).data)

    def post(self, request):
        department_id = request.data.get("department_id")
        if department_id:
            dept = generics.get_object_or_404(Department, pk=department_id)
        else:
            dept, _ = Department.objects.get_or_create(
                name="Computer Science and Information Technology",
                university="Kampala University",
            )
        code = (request.data.get("code") or "").strip().upper()[:32]
        name = (request.data.get("name") or "").strip()[:150]
        inst_type = (request.data.get("institution_type") or "UNIVERSITY").strip().upper()
        if inst_type not in ("UNIVERSITY", "SECONDARY"):
            inst_type = "UNIVERSITY"
        level = (request.data.get("level") or ("Secondary" if inst_type == "SECONDARY" else "Undergraduate")).strip()[:60]
        if not code or not name:
            return Response({"success": False, "message": "Course code and name are required."}, status=400)
        if Course.objects.filter(department=dept, code__iexact=code).exists():
            return Response({"success": False, "message": "Course code already exists in this department."}, status=400)
        course = Course.objects.create(
            department=dept,
            code=code,
            name=name,
            institution_type=inst_type,
            level=level,
            description=(request.data.get("description") or "").strip(),
        )
        course.instructors.add(request.user)
        return ok(CourseSerializer(course).data, "Course created & assigned to you", status=201)


class StaffCourseRosterView(APIView):
    permission_classes = [IsTeachingStaff]

    def get(self, request, course_id):
        course = generics.get_object_or_404(Course, pk=course_id)
        if not _check_course_instructor(request.user, course):
            return Response({"success": False, "message": "Access denied: course not assigned to you."}, status=403)
        enrolls = CourseEnrollment.objects.filter(course=course, status=CourseEnrollment.Status.ACTIVE).select_related("student", "student__student_profile")
        return ok(
            [
                {
                    "id": e.id,
                    "student_id": e.student_id,
                    "username": e.student.username,
                    "display_name": e.student.display_name,
                    "institution_type": getattr(e.student, "student_profile", None).institution_type if hasattr(e.student, "student_profile") else "UNIVERSITY",
                    "campus": getattr(e.student, "student_profile", None).campus if hasattr(e.student, "student_profile") else "",
                    "enrolled_at": e.enrolled_at,
                }
                for e in enrolls
            ]
        )

    def post(self, request, course_id):
        from django.contrib.auth import get_user_model

        User = get_user_model()
        course = generics.get_object_or_404(Course, pk=course_id)
        if not _check_course_instructor(request.user, course):
            return Response({"success": False, "message": "Access denied: course not assigned to you."}, status=403)
        username = (request.data.get("username") or "").strip()
        student = User.objects.filter(username__iexact=username, is_active=True).first()
        if not student:
            return Response({"success": False, "message": "Student username not found."}, status=404)
        enr, _ = CourseEnrollment.objects.update_or_create(
            course=course,
            student=student,
            defaults={"status": CourseEnrollment.Status.ACTIVE, "added_by": request.user},
        )
        return ok({"id": enr.id, "username": student.username}, f"Enrolled @{student.username} in {course.code}", status=201)

    def delete(self, request, course_id):
        course = generics.get_object_or_404(Course, pk=course_id)
        if not _check_course_instructor(request.user, course):
            return Response({"success": False, "message": "Access denied: course not assigned to you."}, status=403)
        username = (request.data.get("username") or request.query_params.get("username") or "").strip()
        CourseEnrollment.objects.filter(course=course, student__username__iexact=username).delete()
        return ok({"ok": True}, f"Removed @{username} from {course.code}")


class StaffCourseNotesView(APIView):
    permission_classes = [IsTeachingStaff]

    def get_parsers(self):
        from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
        return [MultiPartParser(), FormParser(), JSONParser()]

    def get(self, request, course_id):
        from apps.knowledge_base.models import UploadedDocument

        course = generics.get_object_or_404(Course, pk=course_id)
        if not _check_course_instructor(request.user, course):
            return Response({"success": False, "message": "Access denied: course not assigned to you."}, status=403)
        docs = UploadedDocument.objects.filter(course=course, is_archived=False)
        return ok([{"id": d.id, "title": d.title, "chunk_count": d.chunk_count, "excerpt": d.extracted_text[:280], "created_at": d.created_at} for d in docs])

    def post(self, request, course_id):
        from apps.knowledge_base.document_parser import digest_uploaded_document
        from apps.knowledge_base.models import UploadedDocument

        course = generics.get_object_or_404(Course, pk=course_id)
        if not _check_course_instructor(request.user, course):
            return Response({"success": False, "message": "Access denied: course not assigned to you."}, status=403)
        title = (request.data.get("title") or "").strip()[:200]
        raw_text = (request.data.get("content") or request.data.get("extracted_text") or "").strip()
        file_obj = request.FILES.get("file")
        if file_obj and not title:
            title = file_obj.name.rsplit(".", 1)[0][:200] or file_obj.name[:200]
        if not title or not (raw_text or file_obj):
            return Response({"success": False, "message": "Note title and content/file are required."}, status=400)
        doc = UploadedDocument.objects.create(
            title=title,
            file=file_obj,
            extracted_text=raw_text,
            chunk_count=0,
            file_size_bytes=file_obj.size if file_obj else len(raw_text.encode("utf-8")),
            content_type=getattr(file_obj, "content_type", "text/plain") if file_obj else "text/plain",
            status=UploadedDocument.DocStatus.PENDING,
            institution_type=course.institution_type,
            category_name="Lecture Notes",
            campus="ALL",
            course=course,
            uploaded_by=request.user,
        )
        digest_uploaded_document(doc, manual_text=raw_text)
        return ok(
            {
                "id": doc.id,
                "title": doc.title,
                "course_code": course.code,
                "status": doc.status,
                "page_count": doc.page_count,
                "chunk_count": doc.chunk_count,
                "error_message": doc.error_message,
            },
            "Lecture notes uploaded",
            status=201,
        )


class StaffCourseStrugglesView(APIView):
    permission_classes = [IsTeachingStaff]

    def get(self, request, course_id):
        course = generics.get_object_or_404(Course, pk=course_id)
        if not _check_course_instructor(request.user, course):
            return Response({"success": False, "message": "Access denied: course not assigned to you."}, status=403)
        attempts = QuizAttempt.objects.filter(quiz__course=course).select_related("quiz").prefetch_related("quiz__questions")
        stats = {}
        for att in attempts[:200]:
            ans = att.answers or {}
            for q in att.quiz.questions.all():
                entry = stats.setdefault(q.id, {"question_id": q.id, "quiz_title": att.quiz.title, "question_text": q.question_text, "attempts": 0, "missed": 0})
                chosen = ans.get(str(q.id))
                if chosen is None:
                    chosen = ans.get(q.id)
                entry["attempts"] += 1
                if chosen != q.correct_index:
                    entry["missed"] += 1
        rows = []
        for entry in stats.values():
            total = entry["attempts"] or 1
            rows.append({**entry, "miss_rate_pct": round((entry["missed"] / total) * 100)})
        rows.sort(key=lambda r: (-r["miss_rate_pct"], -r["missed"]))
        return ok({"course_code": course.code, "anonymized_topics": rows[:20]})


class StaffQuizManageView(APIView):
    permission_classes = [IsTeachingStaff]

    def get(self, request):
        inst_type = (request.query_params.get("institution_type") or "").strip().upper()
        qs = Quiz.objects.select_related("course").prefetch_related("questions")
        if request.user.role not in roles.ADMIN_ROLES:
            qs = qs.filter(course__instructors=request.user) | Quiz.objects.filter(created_by=request.user)
            qs = qs.distinct()
        if inst_type in ("UNIVERSITY", "SECONDARY"):
            qs = qs.filter(course__institution_type=inst_type)
        return ok(QuizDetailSerializer(qs, many=True).data)

    def post(self, request):
        course_id = request.data.get("course_id")
        course = generics.get_object_or_404(Course, pk=course_id)
        if not _check_course_instructor(request.user, course):
            return Response({"success": False, "message": "You can only create quizzes for your assigned courses."}, status=403)
        title = (request.data.get("title") or "").strip()[:180]
        questions_data = request.data.get("questions") or []
        if not title or not questions_data:
            return Response({"success": False, "message": "Quiz title and questions are required."}, status=400)
        with transaction.atomic():
            quiz = Quiz.objects.create(
                title=title,
                course_code=course.code,
                department=course.department.name[:120],
                course=course,
                campus=(request.data.get("campus") or "Kampala University")[:60],
                difficulty=(request.data.get("difficulty") or "INTERMEDIATE").upper(),
                description=(request.data.get("description") or "").strip(),
                scheduled_at=request.data.get("scheduled_at") or None,
                closes_at=request.data.get("closes_at") or None,
                results_released=bool(request.data.get("results_released", True)),
                created_by=request.user,
                is_active=True,
            )
            for idx, q in enumerate(questions_data, start=1):
                q_text = (q.get("question_text") or "").strip()
                options = [str(o).strip() for o in (q.get("options") or []) if str(o).strip()]
                if not q_text or len(options) < 2:
                    continue
                correct_idx = max(0, min(len(options) - 1, int(q.get("correct_index") or 0)))
                QuizQuestion.objects.create(
                    quiz=quiz,
                    order=idx,
                    question_text=q_text,
                    options=options,
                    correct_index=correct_idx,
                    explanation=(q.get("explanation") or "").strip(),
                )
        try:
            from apps.messaging.views import publish_system_friend_post

            publish_system_friend_post(
                request.user,
                "QUIZ_ALERT",
                f"Course Quiz Published: {quiz.title}",
                f"{course.code} ({course.name}) — Open CS Quizzes to attempt.",
            )
        except Exception:  # noqa: BLE001
            pass
        return ok(QuizDetailSerializer(quiz).data, "Course quiz created", status=201)

    def patch(self, request, pk):
        quiz = generics.get_object_or_404(Quiz, pk=pk)
        if request.user.role not in roles.ADMIN_ROLES:
            owns_course = quiz.course and quiz.course.instructors.filter(id=request.user.id).exists()
            if quiz.created_by_id != request.user.id and not owns_course:
                return Response({"success": False, "message": "Access denied."}, status=403)
        for field in ("title", "description", "is_active", "results_released", "scheduled_at", "closes_at"):
            if field in request.data:
                setattr(quiz, field, request.data[field])
        quiz.save()
        return ok(QuizListSerializer(quiz).data, "Course quiz updated")


class ModeratorProctoringView(APIView):
    permission_classes = [IsModeratorRole]

    def get(self, request):
        status_filter = (request.query_params.get("status") or "").strip().upper()
        qs = QuizAttempt.objects.select_related("user", "quiz", "reviewed_by").order_by("-completed_at")
        if status_filter:
            qs = qs.filter(proctor_status=status_filter)
        else:
            qs = qs.exclude(proctor_status="CLEAN") | QuizAttempt.objects.filter(tab_switches__gte=1)
        return ok(QuizAttemptSerializer(qs.distinct()[:60], many=True).data)

    def patch(self, request, pk):
        attempt = generics.get_object_or_404(QuizAttempt, pk=pk)
        next_status = (request.data.get("proctor_status") or "FLAGGED").strip().upper()
        if next_status not in ("CLEAN", "ALERT", "FLAGGED", "CLEARED", "ESCALATED"):
            return Response({"success": False, "message": "Invalid proctor status."}, status=400)
        attempt.proctor_status = next_status
        attempt.proctor_notes = (request.data.get("proctor_notes") or attempt.proctor_notes).strip()[:1000]
        attempt.reviewed_by = request.user
        attempt.save(update_fields=["proctor_status", "proctor_notes", "reviewed_by"])
        audit.record("moderator.proctoring_reviewed", actor=request.user, obj=attempt, new={"proctor_status": next_status}, request=request)
        return ok(QuizAttemptSerializer(attempt).data, f"Attempt marked {next_status}")


class QuizMeFromTopicView(APIView):
    """Generate an instant 5-to-10 question practice quiz from an AI explanation without altering daily quizzes."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        import re

        topic = (request.data.get("topic") or "AI Practice Topic").strip()[:140]
        content = (request.data.get("content") or "").strip()[:4000]
        try:
            num_q = max(5, min(10, int(request.data.get("num_questions") or 5)))
        except (TypeError, ValueError):
            num_q = 5

        if not content and not topic:
            return Response({"success": False, "message": "Provide topic or explanation content."}, status=400)

        sentences = [s.strip() for s in re.split(r"(?<=[.!?\n])\s+", content or topic) if len(s.strip()) >= 18]
        if not sentences:
            sentences = [topic]

        prof = getattr(request.user, "student_profile", None)
        campus = (prof.campus if prof and prof.campus else "Kampala University")[:60]
        dept = (prof.department if prof and prof.department else "Computer Science and Information Technology")[:120]

        with transaction.atomic():
            quiz = Quiz.objects.create(
                title=f"Quiz Me: {topic[:130]}",
                course_code="AI-QUIZ",
                department=dept,
                campus=campus,
                difficulty="INTERMEDIATE",
                description=f"Instant {num_q}-question practice assessment generated from your AI chat explanation.",
                time_limit_minutes=max(5, num_q * 2),
                is_ai_generated=True,
                created_by=request.user,
                review_status="APPROVED",
                is_active=True,
            )
            for idx in range(num_q):
                fact = sentences[idx % len(sentences)][:200]
                QuizQuestion.objects.create(
                    quiz=quiz,
                    order=idx + 1,
                    question_text=f"Based on '{topic[:80]}' (Concept {idx + 1}), which statement accurately reflects the explanation?",
                    options=[
                        fact[:130],
                        "It contradicts the core principle explained in the study notes",
                        "It applies only when bypassing standard academic or technical rules",
                        "None of the concepts discussed in the explanation apply here",
                    ],
                    correct_index=0,
                    explanation=f"From your AI study explanation: {fact}",
                )

        quiz = Quiz.objects.prefetch_related("questions").get(pk=quiz.pk)
        return ok({"quiz": QuizDetailSerializer(quiz).data}, f"Generated {num_q}-question practice quiz", status=201)


class ExplainQuizQuestionView(APIView):
    """Step-by-step AI elaboration for a specific quiz question, with optional student follow-up."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        from apps.chatbot.models import AISettings
        from apps.chatbot.orchestrator import get_provider
        from apps.chatbot.providers import FallbackProvider, ProviderError

        qid = request.data.get("question_id")
        follow_up = (request.data.get("follow_up") or "").strip()[:500]
        chosen_idx = request.data.get("chosen_index")
        if qid:
            q = generics.get_object_or_404(QuizQuestion.objects.select_related("quiz"), pk=qid)
            q_text = q.question_text
            options = q.options or []
            correct_ans = options[q.correct_index] if 0 <= q.correct_index < len(options) else ""
            chosen_ans = (
                options[int(chosen_idx)]
                if chosen_idx is not None and str(chosen_idx).isdigit() and 0 <= int(chosen_idx) < len(options)
                else (request.data.get("chosen_answer") or "").strip()
            )
            base_explanation = q.explanation or ""
            resp_qid = q.id
        else:
            q_text = (request.data.get("question_text") or "").strip()
            if not q_text:
                return Response({"success": False, "message": "Provide question_id or question_text."}, status=400)
            options = request.data.get("options") or []
            correct_ans = (request.data.get("correct_answer") or "").strip()
            chosen_ans = (request.data.get("chosen_answer") or "").strip()
            base_explanation = (request.data.get("explanation") or "").strip()
            resp_qid = None

        cfg = AISettings.load()
        provider = get_provider(cfg)
        if not isinstance(provider, FallbackProvider):
            prompt = (
                f"Quiz Question: {q_text}\n"
                f"Options: {options}\n"
                f"Correct Answer: {correct_ans}\n"
                f"Student's Chosen Answer: {chosen_ans or 'Not specified'}\n"
                f"Existing Explanation: {base_explanation or 'N/A'}\n"
                f"Student Follow-up Request: {follow_up or 'Please elaborate step by step why the correct answer is right and why the other options are wrong.'}"
            )
            try:
                resp = provider.generate_response(
                    [{"role": "user", "content": prompt}],
                    {
                        "system_prompt": "You are KUCONNECT AI Tutor. Give a clear, encouraging, step-by-step breakdown of the quiz question and address the student's follow-up directly.",
                        "sources": [],
                        "language": "en",
                        "temperature": 0.25,
                        "max_tokens": 500,
                    },
                )
                return ok({"question_id": resp_qid, "explanation": resp.text})
            except ProviderError:
                pass

        # Deterministic step-by-step fallback
        lines = [
            f"**Step-by-Step Breakdown for:** {q_text}",
            f"1. **Correct Answer:** {correct_ans}",
        ]
        if chosen_ans and chosen_ans != correct_ans:
            lines.append(f"2. **Why '{chosen_ans}' is incorrect:** It does not satisfy the key rule tested in this question.")
        if base_explanation:
            lines.append(f"3. **Core Concept:** {base_explanation}")
        if follow_up:
            lines.append(f"4. **Addressing your follow-up ('{follow_up}'):** Focus on how '{correct_ans}' directly resolves the condition stated in the question, and test it with a small concrete example.")
        return ok({"question_id": resp_qid, "explanation": "\n".join(lines)})


class WeakTopicRemediationView(APIView):
    """Identify lowest-scoring course units/topics from a student's quiz history and suggest targeted drills."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        attempts = (
            QuizAttempt.objects.filter(user=request.user, total__gt=0)
            .select_related("quiz")
            .order_by("-completed_at")[:100]
        )
        buckets = {}
        for att in attempts:
            code = att.quiz.course_code or "GENERAL"
            key = (code, att.quiz.title)
            pct = (att.score / att.total) * 100.0
            entry = buckets.setdefault(
                key,
                {
                    "course_code": code,
                    "department": att.quiz.department or "",
                    "topic_title": att.quiz.title,
                    "quiz_id": att.quiz_id,
                    "attempts": 0,
                    "pct_sum": 0.0,
                    "best_pct": 0.0,
                },
            )
            entry["attempts"] += 1
            entry["pct_sum"] += pct
            entry["best_pct"] = max(entry["best_pct"], pct)

        ranked = []
        for entry in buckets.values():
            avg_pct = round(entry["pct_sum"] / entry["attempts"], 1)
            ranked.append(
                {
                    "course_code": entry["course_code"],
                    "department": entry["department"],
                    "topic_title": entry["topic_title"],
                    "quiz_id": entry["quiz_id"],
                    "attempts": entry["attempts"],
                    "avg_percentage": avg_pct,
                    "best_percentage": round(entry["best_pct"], 1),
                    "needs_remediation": avg_pct < 70.0,
                    "revision_prompt": f"Explain the core concepts and common exam mistakes in {entry['course_code']} ({entry['topic_title']}) with clear examples.",
                }
            )
        ranked.sort(key=lambda r: r["avg_percentage"])
        weak = [r for r in ranked if r["needs_remediation"]][:5] or ranked[:3]
        return ok({"weak_topics": weak, "total_topics_analyzed": len(ranked)})
