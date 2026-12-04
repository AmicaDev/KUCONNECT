from django.contrib import admin, messages
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.core.exceptions import _flatten

from . import services
from .models import Department, DepartmentMember, SupportTicket, TicketEvent


class MemberInline(admin.TabularInline):
    model = DepartmentMember
    extra = 0
    autocomplete_fields = ("user",)


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "email", "is_active", "sort_order")
    list_editable = ("is_active", "sort_order")
    search_fields = ("name", "slug")
    inlines = [MemberInline]


class EventInline(admin.TabularInline):
    model = TicketEvent
    extra = 0
    can_delete = False
    fields = ("created_at", "kind", "actor", "internal", "body", "data")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(SupportTicket)
class SupportTicketAdmin(admin.ModelAdmin):
    """Changes go through actions so every rule, event and notification applies. A dashboard follows in Phase 9."""

    list_display = ("number", "subject", "department", "status", "priority", "assigned_to", "created_at")
    list_filter = ("status", "priority", "department")
    search_fields = ("number", "subject", "requester_email", "requester_name")
    inlines = [EventInline]
    actions = ["take_ticket", "start_work", "mark_resolved"]
    fields = ("number", "subject", "description", "requester_name", "requester_email", "student_number",
              "department", "priority", "status", "assigned_to", "routing_source", "ai_summary",
              "conversation_excerpt", "created_at", "updated_at", "resolved_at", "closed_at")
    readonly_fields = fields

    def get_queryset(self, request):
        return services.visible_tickets(request.user).select_related("department", "assigned_to")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def _each(self, request, queryset, **change):
        for ticket in queryset:
            try:
                services.update_ticket(ticket, request.user, **change)
            except (ValidationError, PermissionDenied) as exc:
                text = " ".join(item["detail"] for item in _flatten(exc.detail))
                self.message_user(request, f"{ticket.number}: {text}", level=messages.ERROR)

    @admin.action(description="Assign to me")
    def take_ticket(self, request, queryset):
        self._each(request, queryset, assignee=request.user.username)

    @admin.action(description="Mark in progress")
    def start_work(self, request, queryset):
        self._each(request, queryset, status=SupportTicket.Status.IN_PROGRESS)

    @admin.action(description="Mark resolved")
    def mark_resolved(self, request, queryset):
        self._each(request, queryset, status=SupportTicket.Status.RESOLVED)
