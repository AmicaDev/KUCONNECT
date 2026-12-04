from django.contrib import admin

from .models import Announcement, Notification, WhatsNewRelease


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ("title", "priority", "audience", "campus", "is_active", "published_at")
    list_filter = ("priority", "audience", "is_active")
    search_fields = ("title", "body")


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("recipient", "category", "title", "is_read", "created_at")
    list_filter = ("category", "is_read")
    search_fields = ("title", "message", "recipient__username", "recipient__email")


@admin.register(WhatsNewRelease)
class WhatsNewReleaseAdmin(admin.ModelAdmin):
    list_display = ("version", "title", "released_at")
    search_fields = ("version", "title", "summary")
