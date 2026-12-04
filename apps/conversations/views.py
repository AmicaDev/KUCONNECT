from django.db.models import Count, OuterRef, Q, Subquery
from django.utils import timezone
from rest_framework import generics, mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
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

