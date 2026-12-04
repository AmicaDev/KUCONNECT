from rest_framework import serializers

from .models import ChatMessage, ChatSession, Feedback


class SessionSerializer(serializers.ModelSerializer):
    message_count = serializers.SerializerMethodField()
    owner_username = serializers.CharField(source="user.username", read_only=True, default="")
    owner_name = serializers.SerializerMethodField()

    class Meta:
        model = ChatSession
        fields = (
            "public_id", "title", "category", "language", "message_count",
            "owner_username", "owner_name", "is_deleted", "deleted_at",
            "created_at", "updated_at", "last_message_at",
        )
        read_only_fields = fields

    def get_owner_name(self, obj) -> str:
        return obj.user.display_name if obj.user else "Guest"

    def get_message_count(self, obj) -> int:
        count = getattr(obj, "message_count", None)
        return count if count is not None else obj.messages.filter(superseded=False).count()


class MessageSerializer(serializers.ModelSerializer):
    confidence_band = serializers.CharField(source="band", read_only=True)
    suggestions = serializers.SerializerMethodField()

    class Meta:
        model = ChatMessage
        # No internal ids, scores, provider names or metadata are exposed.
        fields = ("public_id", "sender", "content", "language", "confidence_band", "grounded", "sources",
                  "suggestions", "escalation_offered", "created_at")
        read_only_fields = fields

    def get_suggestions(self, obj) -> list:
        if obj.sender != ChatMessage.Sender.ASSISTANT:
            return []
        return list((obj.meta or {}).get("suggestions") or [])


class ChatInputSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=1000, trim_whitespace=True)
    session_id = serializers.UUIDField(required=False)

    def validate_message(self, value):
        if "\x00" in value:
            raise serializers.ValidationError("Message contains invalid characters.")
        return value


class RenameSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=120)

    def validate_title(self, value):
        if "<" in value or ">" in value:
            raise serializers.ValidationError("Titles cannot contain < or >.")
        return value.strip()


class FeedbackInputSerializer(serializers.Serializer):
    message_id = serializers.UUIDField()
    rating = serializers.ChoiceField(choices=Feedback.Rating.choices)
    reason = serializers.ChoiceField(choices=Feedback.Reason.choices, required=False, allow_blank=True)
    comment = serializers.CharField(required=False, allow_blank=True, max_length=500)

    def validate(self, attrs):
        if attrs["rating"] == Feedback.Rating.DOWN and not attrs.get("reason"):
            raise serializers.ValidationError({"reason": ["Tell us what was wrong."]})
        return attrs


class FeedbackReviewSerializer(serializers.Serializer):
    """What a knowledge manager sees when reviewing a reported answer. No person is identified."""

    rating = serializers.CharField()
    reason = serializers.CharField()
    comment = serializers.CharField()
    created_at = serializers.DateTimeField()
    question = serializers.SerializerMethodField()
    answer = serializers.CharField(source="message.content")
    band = serializers.CharField(source="message.band")
    sources = serializers.SerializerMethodField()

    def get_question(self, obj) -> str:
        from apps.core.privacy import redact_personal

        return redact_personal(getattr(obj, "question", "") or "")[:500]

    def get_sources(self, obj) -> list:
        return [{"title": s.get("title"), "source_name": s.get("source_name"), "department": s.get("department")}
                for s in (obj.message.sources or [])]
