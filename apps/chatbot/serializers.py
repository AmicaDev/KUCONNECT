from rest_framework import serializers

from .models import AISettings, AIProviderLog


class AISettingsSerializer(serializers.ModelSerializer):
    prompt_fingerprint = serializers.CharField(read_only=True)
    updated_by_name = serializers.SerializerMethodField()

    class Meta:
        model = AISettings
        fields = (
            "enabled",
            "provider",
            "model",
            "temperature",
            "max_response_tokens",
            "threshold_high",
            "threshold_medium",
            "threshold_low",
            "fallback_message",
            "supported_languages",
            "system_prompt",
            "history_turns",
            "cache_seconds",
            "citation_strictness",
            "group_ai_enabled",
            "group_ai_auto_reply_rules",
            "prompt_fingerprint",
            "updated_at",
            "updated_by_name",
        )
        read_only_fields = ("updated_at", "prompt_fingerprint", "updated_by_name")

    def get_updated_by_name(self, obj) -> str:
        return obj.updated_by.display_name if obj.updated_by else ""

    def validate(self, attrs):
        high = attrs.get("threshold_high", getattr(self.instance, "threshold_high", 0.75))
        medium = attrs.get("threshold_medium", getattr(self.instance, "threshold_medium", 0.5))
        low = attrs.get("threshold_low", getattr(self.instance, "threshold_low", 0.3))
        if not (high > medium > low):
            raise serializers.ValidationError({"thresholds": "Thresholds must satisfy high > medium > low."})

        langs = attrs.get("supported_languages", getattr(self.instance, "supported_languages", ["en", "sw"]))
        if not isinstance(langs, list) or not langs or not set(langs) <= {"en", "sw"}:
            raise serializers.ValidationError({"supported_languages": 'Use a non-empty list drawn from ["en", "sw"].'})
        return attrs


class AIProviderLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIProviderLog
        fields = (
            "id",
            "provider",
            "model",
            "ok",
            "error_kind",
            "latency_ms",
            "session_public_id",
            "prompt_tokens",
            "completion_tokens",
            "created_at",
        )
