from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from . import audit
from .models import AuditLog, StudentProfile, User

_PRIVILEGED_FIELDS = ("role", "is_staff", "is_superuser", "groups", "user_permissions")


class StudentProfileInline(admin.StackedInline):
    model = StudentProfile
    can_delete = False
    extra = 0


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = ("username", "email", "role", "email_verified", "is_active", "created_at")
    list_filter = ("role", "email_verified", "is_active", "is_staff")
    search_fields = ("username", "email", "first_name", "last_name")
    ordering = ("-created_at",)
    inlines = [StudentProfileInline]
    fieldsets = DjangoUserAdmin.fieldsets + (
        ("KU Connect", {"fields": ("role", "email_verified", "created_at", "updated_at")}),
    )
    add_fieldsets = DjangoUserAdmin.add_fieldsets + (
        ("KU Connect", {"fields": ("email", "role")}),
    )

    def get_readonly_fields(self, request, obj=None):
        readonly = ["created_at", "updated_at", "last_login", "date_joined"]
        if not request.user.is_superuser:  # only superusers may change privileges
            readonly.extend(_PRIVILEGED_FIELDS)
        return readonly

    def save_model(self, request, obj, form, change):
        original = User.objects.filter(pk=obj.pk).first() if change else None
        super().save_model(request, obj, form, change)
        if original is None:
            return
        for field, action in (("role", "user.role_changed"), ("is_active", "user.active_changed")):
            before, after = getattr(original, field), getattr(obj, field)
            if before != after:
                audit.record(action, actor=request.user, obj=obj, previous={field: before},
                             new={field: after}, request=request)


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "action", "actor", "object_type", "object_id", "ip_address")
    list_filter = ("action", "object_type")
    search_fields = ("action", "object_id", "actor__username")
    readonly_fields = [f.name for f in AuditLog._meta.fields]
    ordering = ("-created_at",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
