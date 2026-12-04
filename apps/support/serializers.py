from django.utils import timezone
from rest_framework import serializers

from .models import Department, SupportTicket


def _no_control_chars(value: str) -> str:
    if "\x00" in value:
        raise serializers.ValidationError("This text contains characters that are not allowed.")
    return value.strip()


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ("name", "slug", "description")


class TicketCreateSerializer(serializers.Serializer):
    subject = serializers.CharField(max_length=150, validators=[_no_control_chars])
    description = serializers.CharField(max_length=4000, validators=[_no_control_chars])
    department = serializers.SlugField(required=False, allow_blank=True)
    priority = serializers.ChoiceField(choices=[("LOW", "Low"), ("NORMAL", "Normal")], required=False)
    requester_name = serializers.CharField(max_length=120, required=False, allow_blank=True, validators=[_no_control_chars])
    requester_email = serializers.EmailField(max_length=254, required=False, allow_blank=True)
    student_number = serializers.RegexField(r"^[A-Za-z0-9/\-]{3,32}$", required=False, allow_blank=True,
                                            error_messages={"invalid": "Use letters, numbers, / and - only."})
    session_id = serializers.UUIDField(required=False)
    include_conversation = serializers.BooleanField(required=False, default=True)


class TicketUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=SupportTicket.Status.choices, required=False)
    priority = serializers.ChoiceField(choices=SupportTicket.Priority.choices, required=False)
    department = serializers.SlugField(required=False)
    assigned_to = serializers.CharField(required=False, allow_null=True, allow_blank=True, max_length=150)


class CommentSerializer(serializers.Serializer):
    body = serializers.CharField(max_length=4000, validators=[_no_control_chars])
    internal = serializers.BooleanField(required=False, default=False)


class TicketSerializer(serializers.ModelSerializer):
    """Queue and list view. Pass context {"staff": True} for staff fields."""

    department = DepartmentSerializer(read_only=True)
    assigned_to = serializers.SerializerMethodField()
    age_hours = serializers.SerializerMethodField()

    class Meta:
        model = SupportTicket
        fields = ("public_id", "number", "subject", "status", "priority", "department", "assigned_to",
                  "age_hours", "created_at", "updated_at", "resolved_at")

    def get_assigned_to(self, obj):
        if not obj.assigned_to_id:
            return None
        return obj.assigned_to.username if self.context.get("staff") else "KU Support"

    def get_age_hours(self, obj):
        if obj.status in (SupportTicket.Status.RESOLVED, SupportTicket.Status.CLOSED):
            return None
        return int((timezone.now() - obj.created_at).total_seconds() // 3600)


class TicketDetailSerializer(TicketSerializer):
    events = serializers.SerializerMethodField()

    class Meta(TicketSerializer.Meta):
        fields = TicketSerializer.Meta.fields + ("description", "requester_name", "requester_email",
                                                 "student_number", "events")

    def to_representation(self, obj):
        data = super().to_representation(obj)
        if self.context.get("staff"):
            data.update(ai_summary=obj.ai_summary, conversation_excerpt=obj.conversation_excerpt,
                        routing_source=obj.routing_source, include_conversation=obj.include_conversation)
        return data

    def get_events(self, obj):
        staff = self.context.get("staff")
        out = []
        for event in obj.events.all():
            if event.internal and not staff:
                continue
            if staff:
                who = event.actor.username if event.actor_id else "system"
            else:
                who = "You" if event.actor_id and event.actor_id == obj.user_id else ("KU Support" if event.actor_id else "System")
            item = {"kind": event.kind, "body": event.body, "actor": who, "created_at": event.created_at,
                    "data": event.data if staff or event.kind in ("STATUS", "CREATED") else {}}
            if staff:
                item["internal"] = event.internal
            out.append(item)
        return out
