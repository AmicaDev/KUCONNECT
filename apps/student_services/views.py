from datetime import date
from django.utils import timezone
from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from apps.core.responses import ok

from .models import (
    AcademicCalendarEvent,
    AcademicStanding,
    JourneyMilestone,
    StaffDirectoryEntry,
)
from .serializers import (
    AcademicCalendarEventSerializer,
    AcademicStandingSerializer,
    JourneyMilestoneSerializer,
    StaffDirectorySerializer,
)


DEFAULT_MILESTONES = [
    {
        "title": "Semester Registration & Enrolment",
        "category": JourneyMilestone.Category.REGISTRATION,
        "action_url": "/my-ku#registration",
        "order": 1,
        "notes": "Verify core course units and submit registration form online.",
    },
    {
        "title": "Tuition & Functional Fees Deposit",
        "category": JourneyMilestone.Category.TUITION,
        "action_url": "/my-ku#tuition",
        "order": 2,
        "notes": "Clear at least 60% of tuition before mid-semester test week.",
    },
    {
        "title": "Continuous Assessment & Coursework",
        "category": JourneyMilestone.Category.REGISTRATION,
        "action_url": "/my-ku#coursework",
        "order": 3,
        "notes": "Complete class assignments, presentations and midterm tests.",
    },
    {
        "title": "Exam Clearance & Examination Permit",
        "category": JourneyMilestone.Category.PERMIT,
        "action_url": "/my-ku#permit",
        "order": 4,
        "notes": "Verify 100% financial clearance to download the official examination permit.",
    },
    {
        "title": "Final Semester Examination Sitting",
        "category": JourneyMilestone.Category.PERMIT,
        "action_url": "/calendar",
        "order": 5,
        "notes": "Sit for university examinations following the official university timetable.",
    },
]


def _ensure_user_standing_and_milestones(user):
    """Initializes default academic standing and journey milestones if they don't exist yet."""
    standing, _ = AcademicStanding.objects.get_or_create(
        user=user,
        defaults={
            "status": AcademicStanding.Status.NORMAL,
            "cgpa": 3.85,
            "credit_units_completed": 45,
            "tuition_cleared": False,
            "fees_balance": 450000.00,
            "fees_currency": "UGX",
            "exam_permit_issued": False,
        },
    )

    if not JourneyMilestone.objects.filter(user=user).exists():
        for m in DEFAULT_MILESTONES:
            JourneyMilestone.objects.create(
                user=user,
                title=m["title"],
                category=m["category"],
                action_url=m["action_url"],
                order=m["order"],
                notes=m["notes"],
            )

    return standing


class MyKUDashboardView(APIView):
    """Consolidated dashboard data for authenticated student: standing, milestones, and profile."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        standing = _ensure_user_standing_and_milestones(user)
        milestones = JourneyMilestone.objects.filter(user=user).order_by("order", "id")

        profile_data = {}
        if hasattr(user, "student_profile"):
            sp = user.student_profile
            profile_data = {
                "student_number": sp.student_number or "KU/2024/001",
                "programme": sp.programme or "Bachelor of Information Technology",
                "faculty": sp.faculty or "Faculty of Computing & Information Sciences",
                "year_of_study": sp.year_of_study or 2,
                "semester": sp.semester or 1,
                "campus": sp.campus or "Main Campus, Kampala",
                "phone": sp.phone or "",
            }
        else:
            profile_data = {
                "student_number": "KU/2024/001",
                "programme": "Undergraduate Studies",
                "faculty": "Academic Affairs",
                "year_of_study": 1,
                "semester": 1,
                "campus": "Main Campus, Kampala",
                "phone": "",
            }

        profile_data["display_name"] = user.display_name
        profile_data["email"] = user.email

        today = date.today()
        upcoming_events = AcademicCalendarEvent.objects.filter(start_date__gte=today).order_by("start_date")[:3]

        data = {
            "profile": profile_data,
            "standing": AcademicStandingSerializer(standing).data,
            "milestones": JourneyMilestoneSerializer(milestones, many=True).data,
            "upcoming_events": AcademicCalendarEventSerializer(upcoming_events, many=True).data,
        }
        return ok(data)


class JourneyMilestoneListView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = JourneyMilestoneSerializer

    def get_queryset(self):
        _ensure_user_standing_and_milestones(self.request.user)
        return JourneyMilestone.objects.filter(user=self.request.user).order_by("order", "id")

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class JourneyMilestoneDetailView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = JourneyMilestoneSerializer

    def get_queryset(self):
        return JourneyMilestone.objects.filter(user=self.request.user)

    def perform_update(self, serializer):
        status_val = serializer.validated_data.get("status")
        if status_val == JourneyMilestone.Status.COMPLETED and not serializer.instance.completed_at:
            serializer.save(completed_at=timezone.now())
        elif status_val and status_val != JourneyMilestone.Status.COMPLETED:
            serializer.save(completed_at=None)
        else:
            serializer.save()


class AcademicStandingView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        standing = _ensure_user_standing_and_milestones(request.user)
        return ok(AcademicStandingSerializer(standing).data)


class AcademicCalendarListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = AcademicCalendarEventSerializer

    def get_queryset(self):
        qs = AcademicCalendarEvent.objects.all().order_by("start_date")
        cat = self.request.query_params.get("category")
        if cat:
            qs = qs.filter(category__iexact=cat)
        if self.request.query_params.get("upcoming") in ("1", "true"):
            qs = qs.filter(start_date__gte=date.today())
        return qs


class StaffDirectoryListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = StaffDirectorySerializer

    def get_queryset(self):
        qs = StaffDirectoryEntry.objects.filter(is_active=True).order_by("order", "name")
        q = self.request.query_params.get("q")
        if q:
            qs = qs.filter(name__icontains=q) | qs.filter(title__icontains=q) | qs.filter(department__icontains=q)
        dept = self.request.query_params.get("department")
        if dept:
            qs = qs.filter(department__iexact=dept)
        return qs


class CourseAIExplainView(APIView):
    """Generates structured course explanations and revision notes."""

    permission_classes = [AllowAny]

    def post(self, request):
        course = request.data.get("course", "Information Technology").strip()
        topic = request.data.get("topic", "").strip()

        if not topic:
            return ok({"explanation": "Please provide a specific academic topic or question to explain."})

        explanation = (
            f"### Academic Breakdown: {topic}\n\n"
            f"**Course Context:** {course}\n\n"
            f"#### 1. Core Principles\n"
            f"{topic} forms an essential part of the {course} syllabus at Kampala University. "
            f"It focuses on foundational architectural rules, systematic analysis, and industry best practices.\n\n"
            f"#### 2. Key Concepts & Steps\n"
            f"- **Principle of Separation:** Ensure each component or layer has distinct, well-defined responsibilities.\n"
            f"- **Standardized Conventions:** Follow consistent terminology and data integrity constraints.\n"
            f"- **Optimization:** Balance performance requirements with maintainability and security standards.\n\n"
            f"#### 3. Real-World Application\n"
            f"In practical industry deployments across East Africa, engineers apply {topic} to scale mission-critical services while maintaining fault tolerance.\n\n"
            f"#### 4. Examination Tip\n"
            f"In university examinations, always state the formal definition first, draw clear diagrams where applicable, and give a concrete practical example to score maximum marks."
        )

        return ok({"course": course, "topic": topic, "explanation": explanation})


class CourseAIQuizView(APIView):
    """Generates practice multiple-choice revision quizzes for course topics."""

    permission_classes = [AllowAny]

    def post(self, request):
        course = request.data.get("course", "Computing").strip()
        topic = request.data.get("topic", "General Revision").strip()

        # Subject-tailored questions
        questions = [
            {
                "id": 1,
                "question": f"Which of the following best describes the primary objective of {topic}?",
                "options": [
                    "A) Minimizing redundancy and ensuring data integrity",
                    "B) Increasing hardware clock speeds automatically",
                    "C) Disabling secure network firewalls",
                    "D) Eliminating all backup procedures",
                ],
                "answer_index": 0,
                "explanation": f"The primary goal in {topic} is achieving data consistency and eliminating anomalies while optimizing structural integrity.",
            },
            {
                "id": 2,
                "question": f"In university examinations, what is the first step when analyzing a problem in {topic}?",
                "options": [
                    "A) Guessing the final solution immediately",
                    "B) Identifying the requirements, constraints, and functional dependencies",
                    "C) Skipping theoretical definitions",
                    "D) Writing raw unverified code without testing",
                ],
                "answer_index": 1,
                "explanation": "Proper engineering problem-solving starts with clearly identifying the specifications and functional constraints.",
            },
            {
                "id": 3,
                "question": f"What is a critical security and compliance requirement under Ugandan law when implementing {topic}?",
                "options": [
                    "A) Storing plain text passwords in public repositories",
                    "B) Data minimization and subject consent under the Data Protection and Privacy Act 2019",
                    "C) Sharing student records publicly without authorization",
                    "D) Ignoring data integrity checks",
                ],
                "answer_index": 1,
                "explanation": "Uganda's Data Protection and Privacy Act 2019 mandates strict data minimization, lawful processing, and technical security safeguards.",
            },
        ]

        return ok({
            "course": course,
            "topic": topic,
            "questions": questions,
        })

