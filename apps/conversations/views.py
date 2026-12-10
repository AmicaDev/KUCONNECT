from django.db.models import Count, OuterRef, Q, Subquery
from django.utils import timezone
from rest_framework import generics, mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from rest_framework.permissions import IsAuthenticated
from apps.accounts.permissions import GuestOrAuthenticated, IsAdminRole, IsKnowledgeManager
from apps.chatbot import orchestrator
from apps.core.responses import ok

from . import feedback as feedback_service
from . import services
from .models import ChatMessage, ChatSession, Feedback
from .serializers import (
    ChatInputSerializer,
    FeedbackInputSerializer,
    FeedbackReviewSerializer,
    MessageSerializer,
    RenameSerializer,
    SessionSerializer,
)
from .throttling import ChatActorThrottle, ChatIPThrottle


class ChatMessageView(APIView):
    """Send a message. Requires authenticated user."""

    permission_classes = [IsAuthenticated]
    throttle_classes = [ChatActorThrottle, ChatIPThrottle]

    def post(self, request):
        serializer = ChatInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        session = services.resolve_session(request, serializer.validated_data.get("session_id"))
        turn = orchestrator.answer(session, serializer.validated_data["message"])
        return ok({
            "session": SessionSerializer(session).data,
            "user_message": MessageSerializer(turn.user_message).data,
            "assistant_message": MessageSerializer(turn.assistant_message).data,
        }, status=201)


class ChatSessionViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.DestroyModelMixin,
                         viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = SessionSerializer
    lookup_field = "public_id"

    def get_queryset(self):
        qs = services.sessions_for(self.request).annotate(
            message_count=Count("messages", filter=Q(messages__superseded=False)))
        params = self.request.query_params
        if params.get("category"):
            qs = qs.filter(category=params["category"])
        if params.get("q"):
            term = params["q"][:100]
            in_messages = ChatMessage.objects.filter(content__icontains=term).values("session_id")
            qs = qs.filter(Q(title__icontains=term) | Q(id__in=in_messages))
        return qs.order_by("-updated_at")

    def get_throttles(self):
        if self.action == "regenerate":
            return [ChatActorThrottle(), ChatIPThrottle()]
        return super().get_throttles()

    def partial_update(self, request, *args, **kwargs):
        session = self.get_object()
        serializer = RenameSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        session.title = serializer.validated_data["title"]
        session.save(update_fields=["title", "updated_at"])
        return ok(SessionSerializer(session).data, "Conversation renamed")

    def perform_destroy(self, instance):
        instance.is_deleted = True
        instance.deleted_at = timezone.now()
        instance.deleted_by = self.request.user if self.request.user.is_authenticated else None
        instance.save(update_fields=["is_deleted", "deleted_at", "deleted_by"])

    @action(detail=True, methods=["get"])
    def messages(self, request, public_id=None):
        session = self.get_object()
        page = self.paginate_queryset(session.messages.filter(superseded=False))
        return self.get_paginated_response(MessageSerializer(page, many=True).data)

    @action(detail=True, methods=["post"])
    def regenerate(self, request, public_id=None):
        """Answer the last question again. The same grounding rules apply and the cache is bypassed."""
        session = self.get_object()
        old = session.messages.filter(sender=ChatMessage.Sender.ASSISTANT, superseded=False).order_by("-id").first()
        question = None if old is None else session.messages.filter(
            sender=ChatMessage.Sender.USER, id__lt=old.id).order_by("-id").first()
        if old is None or question is None:
            raise ValidationError({"session": ["There is no answer to regenerate yet."]})
        turn = orchestrator.answer(session, question.content, user_message=question, replaces=old)
        return ok(MessageSerializer(turn.assistant_message).data, "Answer regenerated")


class FeedbackView(APIView):
    """Rate an answer. Sending again changes your earlier rating."""

    permission_classes = [GuestOrAuthenticated]
    throttle_classes = [ChatActorThrottle, ChatIPThrottle]

    def post(self, request):
        serializer = FeedbackInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        fb = feedback_service.submit_feedback(request, d["message_id"], d["rating"], d.get("reason", ""),
                                              d.get("comment", ""))
        return ok({"rating": fb.rating, "reason": fb.reason}, "Thanks for your feedback", status=201)


class FeedbackReviewView(generics.ListAPIView):
    """Reported answers for knowledge managers to review. Shows the exchange, not who sent it."""

    permission_classes = [IsKnowledgeManager]
    serializer_class = FeedbackReviewSerializer

    def get_queryset(self):
        previous_question = ChatMessage.objects.filter(
            session=OuterRef("message__session"), sender=ChatMessage.Sender.USER, id__lt=OuterRef("message_id"),
        ).order_by("-id").values("content")[:1]
        qs = Feedback.objects.filter(rating=Feedback.Rating.DOWN).select_related("message").annotate(
            question=Subquery(previous_question)).order_by("-created_at")
        reason = self.request.query_params.get("reason")
        if reason:
            if reason not in Feedback.Reason.values:
                raise ValidationError({"reason": ["Unknown reason."]})
            qs = qs.filter(reason=reason)
        return qs


class AdminSessionListView(generics.ListAPIView):
    """Admin read-only view of all KUCONNECT AI conversations."""

    permission_classes = [IsAdminRole]
    serializer_class = SessionSerializer

    def get_queryset(self):
        params = self.request.query_params
        deleted_flag = params.get("deleted") in ("1", "true")
        qs = (
            ChatSession.objects.filter(is_deleted=deleted_flag)
            .select_related("user")
            .annotate(message_count=Count("messages", filter=Q(messages__superseded=False)))
            .order_by("-last_message_at", "-updated_at")
        )
        if params.get("category"):
            qs = qs.filter(category=params["category"])
        if params.get("language"):
            qs = qs.filter(language=params["language"])
        if params.get("q"):
            term = params["q"][:100]
            qs = qs.filter(
                Q(title__icontains=term)
                | Q(user__username__icontains=term)
                | Q(user__first_name__icontains=term)
                | Q(user__last_name__icontains=term)
            )
        return qs


class AdminSessionDetailView(generics.RetrieveAPIView):
    """Admin inspection of a conversation's messages."""

    permission_classes = [IsAdminRole]
    serializer_class = SessionSerializer
    lookup_field = "public_id"
    queryset = ChatSession.objects.all()

    def retrieve(self, request, *args, **kwargs):
        session = self.get_object()
        messages = session.messages.filter(superseded=False).order_by("created_at")
        return ok({
            "session": SessionSerializer(session).data,
            "messages": MessageSerializer(messages, many=True).data,
        })


_KU_GRADE_SCALE = [
    ("A", 80, 100, 5.0),
    ("B+", 75, 79, 4.5),
    ("B", 70, 74, 4.0),
    ("C+", 65, 69, 3.5),
    ("C", 60, 64, 3.0),
    ("D+", 55, 59, 2.5),
    ("D", 50, 54, 2.0),
    ("F", 0, 49, 0.0),
]

_GRADE_LETTER_TO_GP = {letter: gp for letter, _, _, gp in _KU_GRADE_SCALE}


def _resolve_grade_point(course_item: dict) -> tuple[str, float]:
    """Convert either a letter grade ('A', 'B+') or numeric mark (0-100) into (letter, grade_point)."""
    raw_grade = str(course_item.get("grade") or "").strip().upper()
    if raw_grade in _GRADE_LETTER_TO_GP:
        return raw_grade, _GRADE_LETTER_TO_GP[raw_grade]
    raw_mark = course_item.get("mark")
    if raw_mark is not None and str(raw_mark).strip() != "":
        try:
            mark = float(raw_mark)
            for letter, low, high, gp in _KU_GRADE_SCALE:
                if low <= mark <= high:
                    return letter, gp
            return ("A", 5.0) if mark > 100 else ("F", 0.0)
        except (TypeError, ValueError):
            pass
    return "C", 3.0


def _classify_cgpa(cgpa: float) -> str:
    if cgpa >= 4.40:
        return "First Class Honours"
    if cgpa >= 3.60:
        return "Second Class Honours (Upper Division)"
    if cgpa >= 2.80:
        return "Second Class Honours (Lower Division)"
    if cgpa >= 2.00:
        return "Pass"
    return "Academic Probation / Below Pass"


class CGPASimulatorView(APIView):
    """Interactive Kampala University CGPA & Retake Impact Simulator."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        from apps.knowledge_base.models import UploadedDocument

        try:
            current_cgpa = max(0.0, min(5.0, float(request.data.get("current_cgpa") or 0.0)))
            completed_cu = max(0.0, float(request.data.get("completed_credit_units") or 0.0))
        except (TypeError, ValueError):
            return Response({"success": False, "message": "Provide valid numeric current_cgpa and completed_credit_units."}, status=400)

        courses = request.data.get("courses") or []
        if not isinstance(courses, list) or len(courses) == 0:
            return Response({"success": False, "message": "Add at least one semester course unit to simulate."}, status=400)

        base_weighted = current_cgpa * completed_cu
        sem_weighted = 0.0
        sem_cu = 0.0
        new_cu_added = 0.0
        retake_gp_delta = 0.0
        breakdown = []

        for idx, c in enumerate(courses[:15], start=1):
            name = str(c.get("name") or f"Course Unit {idx}").strip()[:100]
            try:
                cu = max(1.0, min(10.0, float(c.get("credit_units") or 3.0)))
            except (TypeError, ValueError):
                cu = 3.0
            letter, gp = _resolve_grade_point(c)
            is_retake = bool(c.get("is_retake"))
            try:
                prev_gp = max(0.0, min(5.0, float(c.get("previous_gp") or 0.0)))
            except (TypeError, ValueError):
                prev_gp = 0.0

            sem_weighted += gp * cu
            sem_cu += cu
            if is_retake:
                # Retake replaces prior grade point for the same CU (does not double-count CU)
                retake_gp_delta += (gp - prev_gp) * cu
            else:
                new_cu_added += cu

            breakdown.append(
                {
                    "name": name,
                    "credit_units": cu,
                    "letter": letter,
                    "grade_point": gp,
                    "is_retake": is_retake,
                    "previous_gp": prev_gp if is_retake else None,
                    "weighted_points": round(gp * cu, 2),
                }
            )

        semester_gpa = round(sem_weighted / sem_cu, 2) if sem_cu > 0 else 0.0
        total_cu_after = completed_cu + new_cu_added
        new_courses_weighted = sum(item["weighted_points"] for item in breakdown if not item["is_retake"])
        projected_weighted = base_weighted + new_courses_weighted + retake_gp_delta
        projected_cgpa = round(max(0.0, min(5.0, projected_weighted / total_cu_after)), 2) if total_cu_after > 0 else semester_gpa
        cgpa_delta = round(projected_cgpa - current_cgpa, 2) if completed_cu > 0 else projected_cgpa

        scale_doc = (
            UploadedDocument.objects.filter(
                is_archived=False,
                approval_status=UploadedDocument.ApprovalStatus.APPROVED,
                title__icontains="grading",
            )
            .order_by("-updated_at")
            .first()
        )
        scale_source = f"Uploaded Official Policy: {scale_doc.title}" if scale_doc else "Kampala University Official 5.0 Grading Scale"

        classification = _classify_cgpa(projected_cgpa)
        if cgpa_delta > 0:
            advice = f"Great progress! Your projected CGPA rises by +{cgpa_delta:.2f} to {projected_cgpa:.2f} ({classification})."
        elif cgpa_delta < 0:
            advice = f"Caution: this scenario lowers your CGPA by {cgpa_delta:.2f} to {projected_cgpa:.2f} ({classification}). Focus on lifting lower-credit or retake units to B (4.0) or higher."
        else:
            advice = f"Your projected CGPA holds steady at {projected_cgpa:.2f} ({classification})."

        return ok(
            {
                "current_cgpa": round(current_cgpa, 2),
                "completed_credit_units": completed_cu,
                "semester_gpa": semester_gpa,
                "projected_cgpa": projected_cgpa,
                "cgpa_delta": cgpa_delta,
                "total_credit_units_after": total_cu_after,
                "classification": classification,
                "advice": advice,
                "grading_scale_source": scale_source,
                "grading_scale": [
                    {"letter": ltr, "range": f"{lo}-{hi}", "gp": gp}
                    for ltr, lo, hi, gp in _KU_GRADE_SCALE
                ],
                "courses": breakdown,
            }
        )

