from rest_framework import generics
from rest_framework.views import APIView

from apps.accounts.audit import record as audit_record
from apps.accounts.permissions import IsAdminRole, IsSuperAdmin
from apps.core.responses import ok

from .models import AISettings, AIProviderLog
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
