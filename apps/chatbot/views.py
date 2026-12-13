from django.db.models import Sum
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.audit import record as audit_record
from apps.accounts.permissions import IsAdminRole, IsKnowledgeManager, IsModeratorRole, IsSuperAdmin
from apps.core.responses import ok

from .models import AIProviderLog, AIResponseFlag, AISettings
from .serializers import AISettingsSerializer, AIProviderLogSerializer


class AISettingsView(APIView):
    """Retrieve or update the single row of assistant configuration."""

    def get_permissions(self):
        if self.request.method == "PATCH":
            return [IsSuperAdmin()]
        return [IsAdminRole()]

    def get(self, request):
        settings = AISettings.load()
        serializer = AISettingsSerializer(settings)
        return ok(serializer.data)

    def patch(self, request):
        settings = AISettings.load()
        old_data = {
            "enabled": settings.enabled,
            "provider": settings.provider,
            "model": settings.model,
            "temperature": settings.temperature,
            "max_response_tokens": settings.max_response_tokens,
            "threshold_high": settings.threshold_high,
            "threshold_medium": settings.threshold_medium,
            "threshold_low": settings.threshold_low,
            "fallback_message": settings.fallback_message,
            "supported_languages": settings.supported_languages,
            "prompt_length": len(settings.system_prompt),
            "cache_seconds": settings.cache_seconds,
            "history_turns": settings.history_turns,
        }
        serializer = AISettingsSerializer(settings, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        instance = serializer.save(updated_by=request.user)
        new_data = {
            "enabled": instance.enabled,
            "provider": instance.provider,
            "model": instance.model,
            "temperature": instance.temperature,
            "max_response_tokens": instance.max_response_tokens,
            "threshold_high": instance.threshold_high,
            "threshold_medium": instance.threshold_medium,
            "threshold_low": instance.threshold_low,
            "fallback_message": instance.fallback_message,
            "supported_languages": instance.supported_languages,
            "prompt_length": len(instance.system_prompt),
            "cache_seconds": instance.cache_seconds,
            "history_turns": instance.history_turns,
        }
        audit_record(
            "ai_settings.update",
            actor=request.user,
            obj=instance,
            previous=old_data,
            new=new_data,
            request=request,
        )
        return ok(AISettingsSerializer(instance).data, "AI settings updated")


class AIProviderLogListView(generics.ListAPIView):
    """Logs of external AI provider requests (no content or credentials)."""

    permission_classes = [IsAdminRole]
    serializer_class = AIProviderLogSerializer

    def get_queryset(self):
        qs = AIProviderLog.objects.all()
        provider = self.request.query_params.get("provider")
        if provider:
            qs = qs.filter(provider=provider)
        ok_param = self.request.query_params.get("ok")
        if ok_param in ("true", "1"):
            qs = qs.filter(ok=True)
        elif ok_param in ("false", "0"):
            qs = qs.filter(ok=False)
        return qs


class KnowledgeAIConfigView(APIView):
    permission_classes = [IsKnowledgeManager]

    def get(self, request):
        return ok(AISettingsSerializer(AISettings.load()).data)

    def patch(self, request):
        cfg = AISettings.load()
        serializer = AISettingsSerializer(cfg, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        instance = serializer.save(updated_by=request.user)
        audit_record("knowledge.ai_config_updated", actor=request.user, obj=instance, request=request)
        return ok(AISettingsSerializer(instance).data, "AI & group auto-reply config updated")


class KnowledgeTelemetryView(APIView):
    permission_classes = [IsKnowledgeManager]

    def get(self, request):
        from apps.knowledge_base.models import KnowledgeGap, UploadedDocument

        agg = AIProviderLog.objects.aggregate(
            prompt_tokens=Sum("prompt_tokens"),
            completion_tokens=Sum("completion_tokens"),
        )
        total_calls = AIProviderLog.objects.count()
        error_calls = AIProviderLog.objects.filter(ok=False).count()
        recent_logs = AIProviderLogSerializer(AIProviderLog.objects.all()[:25], many=True).data

        gaps = [
            {
                "id": g.id,
                "question": g.question,
                "occurrences": g.occurrences,
                "avg_confidence": g.avg_confidence,
                "status": g.status,
                "last_asked": g.last_asked,
            }
            for g in KnowledgeGap.objects.order_by("-occurrences", "-last_asked")[:25]
        ]

        docs = UploadedDocument.objects
        rag_sync = {
            "total": docs.count(),
            "processed": docs.filter(
                status__in=[UploadedDocument.DocStatus.READY, UploadedDocument.DocStatus.PROCESSED],
                is_archived=False,
            ).count(),
            "archived": docs.filter(is_archived=True).count(),
            "pending": docs.filter(status=UploadedDocument.DocStatus.PENDING, is_archived=False).count(),
            "failed": docs.filter(status=UploadedDocument.DocStatus.FAILED, is_archived=False).count(),
        }
        return ok(
            {
                "tokens": {
                    "prompt_tokens": agg["prompt_tokens"] or 0,
                    "completion_tokens": agg["completion_tokens"] or 0,
                    "total_tokens": (agg["prompt_tokens"] or 0) + (agg["completion_tokens"] or 0),
                    "total_calls": total_calls,
                    "error_calls": error_calls,
                },
                "recent_logs": recent_logs,
                "unanswered_queries": gaps,
                "rag_sync": rag_sync,
            }
        )


class AIResponseFlagCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        from apps.conversations.models import ChatMessage

        msg_public_id = request.data.get("message_public_id")
        msg = generics.get_object_or_404(ChatMessage, public_id=msg_public_id)
        category = (request.data.get("category") or "HALLUCINATION").strip().upper()
        if category not in AIResponseFlag.Category.values:
            category = "HALLUCINATION"
        details = (request.data.get("details") or "").strip()[:1000]
        flag = AIResponseFlag.objects.create(
            message=msg,
            reporter=request.user,
            category=category,
            details=details,
        )
        return ok({"id": flag.id, "status": flag.status}, "AI response flagged for Moderator review", status=201)


class ModeratorAIFlagView(APIView):
    permission_classes = [IsModeratorRole]

    def get(self, request):
        flags = AIResponseFlag.objects.select_related("message", "reporter", "reviewed_by").all()[:60]
        return ok(
            [
                {
                    "id": f.id,
                    "category": f.category,
                    "status": f.status,
                    "details": f.details,
                    "reporter": f.reporter.username,
                    "ai_response_excerpt": f.message.content[:350],
                    "moderator_notes": f.moderator_notes,
                    "reviewed_by": f.reviewed_by.username if f.reviewed_by else "",
                    "created_at": f.created_at,
                }
                for f in flags
            ]
        )

    def patch(self, request, pk):
        flag = generics.get_object_or_404(AIResponseFlag, pk=pk)
        next_status = (request.data.get("status") or "CONFIRMED").strip().upper()
        if next_status not in AIResponseFlag.Status.values:
            return Response({"success": False, "message": "Invalid flag status."}, status=400)
        flag.status = next_status
        flag.moderator_notes = (request.data.get("moderator_notes") or flag.moderator_notes).strip()[:1000]
        flag.reviewed_by = request.user
        flag.save(update_fields=["status", "moderator_notes", "reviewed_by", "updated_at"])
        audit_record("moderator.ai_flag_reviewed", actor=request.user, obj=flag, new={"status": next_status}, request=request)
        return ok({"id": flag.id, "status": flag.status}, "AI flag updated")
