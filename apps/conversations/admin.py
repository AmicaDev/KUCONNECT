from django.contrib import admin
from django.db.models import Count

from .models import ChatSession, Feedback


@admin.register(ChatSession)
class ChatSessionAdmin(admin.ModelAdmin):
    """Metadata only. Conversation text is private and is not shown in the admin.
    Reviewing a transcript needs the justified, audited access added with moderation (Phase 22)."""

    list_display = ("public_id", "owner", "language", "category", "messages", "created_at", "updated_at")
    list_filter = ("language", "category")
    fields = ("public_id", "user", "language", "category", "created_at", "updated_at", "last_message_at")
    readonly_fields = fields
    ordering = ("-updated_at",)

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("user").annotate(_messages=Count("messages"))

    @admin.display(description="Owner")
    def owner(self, obj):
        return obj.user.username if obj.user_id else "guest"

    @admin.display(description="Messages", ordering="_messages")
    def messages(self, obj):
        return obj._messages

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    """Counts and reasons only. Reading the exchange itself goes through the review API for knowledge managers."""

    list_display = ("created_at", "rating", "reason")
    list_filter = ("rating", "reason")
    fields = ("rating", "reason", "created_at")
    readonly_fields = fields

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
