from rest_framework import serializers

from .models import Announcement, Notification, WhatsNewRelease


class AnnouncementSerializer(serializers.ModelSerializer):
    author_name = serializers.SerializerMethodField()

    class Meta:
        model = Announcement
        fields = (
            "id",
            "title",
            "body",
            "audience",
            "campus",
            "priority",
            "author_name",
            "is_active",
            "published_at",
            "expires_at",
        )
        read_only_fields = ("id", "author_name", "published_at")

    def get_author_name(self, obj) -> str:
        return obj.author.display_name if obj.author else "Kampala University"


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = (
            "id",
            "category",
            "title",
            "message",
            "link",
            "is_read",
            "read_at",
            "created_at",
        )
        read_only_fields = ("id", "category", "title", "message", "link", "created_at")


class WhatsNewReleaseSerializer(serializers.ModelSerializer):
    class Meta:
        model = WhatsNewRelease
        fields = (
            "id",
            "version",
            "title",
            "summary",
            "highlights",
            "released_at",
        )
        read_only_fields = ("id", "released_at")
