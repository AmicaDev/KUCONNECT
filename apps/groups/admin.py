from django.contrib import admin

from .models import GroupMembership, GroupPost, ModerationReport, StudyGroup


class GroupMembershipInline(admin.TabularInline):
    model = GroupMembership
    extra = 1


@admin.register(StudyGroup)
class StudyGroupAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "max_members", "is_private", "creator", "is_active", "created_at")
    list_filter = ("category", "max_members", "is_private", "is_active")
    search_fields = ("name", "description")
    prepopulated_fields = {"slug": ("name",)}
    inlines = [GroupMembershipInline]


@admin.register(GroupMembership)
class GroupMembershipAdmin(admin.ModelAdmin):
    list_display = ("group", "user", "role", "joined_at")
    list_filter = ("role",)
    search_fields = ("group__name", "user__username")


@admin.register(GroupPost)
class GroupPostAdmin(admin.ModelAdmin):
    list_display = ("id", "group", "author", "is_ai_response", "created_at")
    list_filter = ("is_ai_response", "created_at")
    search_fields = ("content", "author__username")


@admin.register(ModerationReport)
class ModerationReportAdmin(admin.ModelAdmin):
    list_display = ("id", "reason", "target_type", "status", "reporter", "reported_user", "created_at")
    list_filter = ("status", "reason", "target_type")
    search_fields = ("details", "reporter__username", "reported_user__username")
