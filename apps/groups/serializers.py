from rest_framework import serializers

from apps.accounts.models import exclude_internal_for_viewer, is_internal_privileged_user, mask_email

from .models import GroupMembership, GroupPost, ModerationReport, StudyGroup


class GroupMembershipSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    display_name = serializers.CharField(source="user.display_name", read_only=True)
    email_masked = serializers.SerializerMethodField()
    user_role = serializers.CharField(source="user.role", read_only=True)
    avatar_color = serializers.SerializerMethodField()

    class Meta:
        model = GroupMembership
        fields = ["id", "username", "display_name", "email_masked", "user_role", "role", "avatar_color", "joined_at"]

    def get_email_masked(self, obj) -> str:
        return mask_email(obj.user.email) if obj.user else ""

    def get_avatar_color(self, obj) -> str:
        if hasattr(obj.user, "student_profile"):
            return obj.user.student_profile.avatar_color
        return "#12306b"


class GroupListSerializer(serializers.ModelSerializer):
    creator_name = serializers.SerializerMethodField()
    member_count = serializers.SerializerMethodField()
    is_member = serializers.SerializerMethodField()

    class Meta:
        model = StudyGroup
        fields = [
            "id",
            "name",
            "slug",
            "description",
            "category",
            "max_members",
            "is_private",
            "creator_name",
            "member_count",
            "is_member",
            "created_at",
        ]

    def get_creator_name(self, obj) -> str:
        req_user = self.context.get("request_user")
        if obj.creator and is_internal_privileged_user(obj.creator) and not is_internal_privileged_user(req_user):
            return "KU Connect"
        return obj.creator.display_name if obj.creator else "KU Connect"

    def get_member_count(self, obj) -> int:
        req_user = self.context.get("request_user")
        return exclude_internal_for_viewer(obj.memberships.all(), req_user, prefix="user__").count()

    def get_is_member(self, obj) -> bool:
        req_user = self.context.get("request_user")
        if not req_user or not req_user.is_authenticated:
            return False
        return obj.memberships.filter(user=req_user).exists()


class GroupDetailSerializer(serializers.ModelSerializer):
    creator_name = serializers.SerializerMethodField()
    member_count = serializers.SerializerMethodField()
    members = serializers.SerializerMethodField()
    current_user_role = serializers.SerializerMethodField()

    class Meta:
        model = StudyGroup
        fields = [
            "id",
            "name",
            "slug",
            "description",
            "category",
            "max_members",
            "is_private",
            "creator_name",
            "member_count",
            "members",
            "current_user_role",
            "created_at",
        ]

    def get_creator_name(self, obj) -> str:
        req_user = self.context.get("request_user")
        if obj.creator and is_internal_privileged_user(obj.creator) and not is_internal_privileged_user(req_user):
            return "KU Connect"
        return obj.creator.display_name if obj.creator else "KU Connect"

    def get_member_count(self, obj) -> int:
        req_user = self.context.get("request_user")
        return exclude_internal_for_viewer(obj.memberships.all(), req_user, prefix="user__").count()

    def get_members(self, obj):
        req_user = self.context.get("request_user")
        qs = exclude_internal_for_viewer(
            obj.memberships.select_related("user", "user__student_profile"),
            req_user,
            prefix="user__",
        )
        return GroupMembershipSerializer(qs, many=True).data

    def get_current_user_role(self, obj):
        req_user = self.context.get("request_user")
        if not req_user or not req_user.is_authenticated:
            return None
        m = obj.memberships.filter(user=req_user).first()
        return m.role if m else None


class CreateGroupSerializer(serializers.ModelSerializer):
    class Meta:
        model = StudyGroup
        fields = ["id", "slug", "name", "description", "category", "max_members", "is_private", "created_at"]
        read_only_fields = ["id", "slug", "created_at"]


class GroupPostSerializer(serializers.ModelSerializer):
    author_username = serializers.CharField(source="author.username", read_only=True)
    author_name = serializers.CharField(source="author.display_name", read_only=True)
    author_avatar_color = serializers.SerializerMethodField()

    class Meta:
        model = GroupPost
        fields = [
            "id",
            "group",
            "author",
            "author_username",
            "author_name",
            "author_avatar_color",
            "content",
            "is_ai_response",
            "created_at",
        ]
        read_only_fields = ["id", "group", "author", "created_at"]

    def get_author_avatar_color(self, obj) -> str:
        if obj.is_ai_response or obj.author.username == "ku.ai":
            return "#7c3aed"
        if hasattr(obj.author, "student_profile"):
            return obj.author.student_profile.avatar_color
        return "#12306b"


class ModerationReportSerializer(serializers.ModelSerializer):
    reporter_username = serializers.CharField(source="reporter.username", read_only=True)
    reported_username = serializers.CharField(source="reported_user.username", read_only=True, allow_null=True)
    reviewed_by_username = serializers.CharField(source="reviewed_by.username", read_only=True, allow_null=True)

    class Meta:
        model = ModerationReport
        fields = [
            "id",
            "reporter_username",
            "reported_username",
            "target_type",
            "target_id",
            "reason",
            "details",
            "status",
            "moderator_notes",
            "reviewed_by_username",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "reporter_username", "created_at", "updated_at"]


class CreateReportSerializer(serializers.Serializer):
    reported_username = serializers.CharField(max_length=150, required=False, allow_blank=True)
    target_type = serializers.CharField(max_length=50, default="POST")
    target_id = serializers.CharField(max_length=100)
    reason = serializers.ChoiceField(choices=ModerationReport.Reason.choices)
    details = serializers.CharField(max_length=2000)
