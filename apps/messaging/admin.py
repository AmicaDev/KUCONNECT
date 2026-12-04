from django.contrib import admin

from .models import DirectMessage, MessageThread, ThreadReadState


class DirectMessageInline(admin.TabularInline):
    model = DirectMessage
    extra = 0
    fields = ("sender", "body", "is_ai_response", "created_at")
    readonly_fields = ("created_at",)


@admin.register(MessageThread)
class MessageThreadAdmin(admin.ModelAdmin):
    list_display = ("id", "thread_type", "title", "last_message_at", "created_at")
    list_filter = ("thread_type",)
    search_fields = ("title", "participants__username")
    inlines = [DirectMessageInline]


@admin.register(DirectMessage)
class DirectMessageAdmin(admin.ModelAdmin):
    list_display = ("id", "thread", "sender", "is_ai_response", "created_at")
    list_filter = ("is_ai_response", "created_at")
    search_fields = ("body", "sender__username")


@admin.register(ThreadReadState)
class ThreadReadStateAdmin(admin.ModelAdmin):
    list_display = ("thread", "user", "last_read_message", "last_read_at")
