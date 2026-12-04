import hashlib

from django.contrib import admin

from apps.accounts import audit, roles

from .models import AIProviderLog, AISettings


def _audit_value(field: str, value):
    if field == "system_prompt":  # long text: record a fingerprint and length instead
        return {"sha256": hashlib.sha256((value or "").encode()).hexdigest()[:16], "length": len(value or "")}
    return value


@admin.register(AISettings)
class AISettingsAdmin(admin.ModelAdmin):
    readonly_fields = ("updated_at", "updated_by")
    fieldsets = (
        ("Provider", {"fields": ("enabled", "provider", "model", "temperature", "max_response_tokens")}),
        ("Confidence thresholds", {"description": "Relative support signals, not probabilities of being correct.",
                                   "fields": ("threshold_high", "threshold_medium", "threshold_low")}),
        ("Behaviour", {"fields": ("supported_languages", "history_turns", "cache_seconds", "fallback_message")}),
        ("System prompt", {"fields": ("system_prompt",)}),
        ("Record", {"fields": ("updated_at", "updated_by")}),
    )

    def has_add_permission(self, request):
        return not AISettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return bool(request.user.is_authenticated and request.user.role == roles.SUPERADMIN)

    def has_view_permission(self, request, obj=None):
        return bool(request.user.is_authenticated and request.user.role in roles.ADMIN_ROLES)

    def save_model(self, request, obj, form, change):
        before = AISettings.objects.filter(pk=1).first()
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)
        if before is None:
            return
        fields = [f.name for f in AISettings._meta.fields if f.name not in ("id", "updated_at", "updated_by")]
        changed = [f for f in fields if getattr(before, f) != getattr(obj, f)]
        if changed:
            audit.record("ai.settings_changed", actor=request.user, obj=obj,
                         previous={f: _audit_value(f, getattr(before, f)) for f in changed},
                         new={f: _audit_value(f, getattr(obj, f)) for f in changed}, request=request)


@admin.register(AIProviderLog)
class AIProviderLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "provider", "model", "ok", "error_kind", "latency_ms", "prompt_tokens", "completion_tokens")
    list_filter = ("provider", "ok", "error_kind")
    readonly_fields = [f.name for f in AIProviderLog._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
