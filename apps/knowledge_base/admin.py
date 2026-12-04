from django.contrib import admin, messages
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.core.exceptions import _flatten

from . import gaps, services
from .models import FAQ, Category, KnowledgeArticle, KnowledgeGap, KnowledgeSource, KnowledgeVersion, Status

_READONLY = ("public_id", "status", "verified_by", "verified_date", "published_at", "version",
             "is_demo", "created_by", "content_edited_by", "updated_by", "created_at", "updated_at")


def _explain(exc) -> str:
    return " ".join(item["detail"] for item in _flatten(exc.detail))


class RecordAdmin(admin.ModelAdmin):
    readonly_fields = _READONLY
    autocomplete_fields = ("category", "source")
    list_filter = ("status", "language", "category", "is_demo")
    actions = ["submit_for_review", "verify_records", "publish_records", "unpublish_records", "archive_records"]

    # Everything is saved through the workflow service so rules cannot be bypassed here.
    def save_model(self, request, obj, form, change):
        try:
            services.save_record(obj, request.user, note="Edited in admin")
        except (ValidationError, PermissionDenied) as exc:
            self.message_user(request, f"Not saved: {_explain(exc)}", level=messages.ERROR)

    def delete_model(self, request, obj):
        try:
            services.delete_record(obj, request.user)
        except (ValidationError, PermissionDenied) as exc:
            self.message_user(request, _explain(exc), level=messages.ERROR)

    def has_delete_permission(self, request, obj=None):
        allowed = super().has_delete_permission(request, obj)
        return allowed and (obj is None or obj.status in (Status.DRAFT, Status.ARCHIVED))

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)
        return actions

    def _run(self, request, queryset, action, **kwargs):
        done = 0
        for record in queryset:
            try:
                services.transition(record, action, request.user, **kwargs)
                done += 1
            except (ValidationError, PermissionDenied) as exc:
                self.message_user(request, f"{record.display_title[:60]}: {_explain(exc)}", level=messages.ERROR)
        if done:
            self.message_user(request, f"{done} record(s): {action} done.", level=messages.SUCCESS)

    @admin.action(description="Submit for review")
    def submit_for_review(self, request, queryset):
        self._run(request, queryset, "submit")

    @admin.action(description="Verify (marks you as the verifier)")
    def verify_records(self, request, queryset):
        self._run(request, queryset, "verify")

    @admin.action(description="Publish")
    def publish_records(self, request, queryset):
        self._run(request, queryset, "publish")

    @admin.action(description="Unpublish")
    def unpublish_records(self, request, queryset):
        self._run(request, queryset, "unpublish")

    @admin.action(description="Archive")
    def archive_records(self, request, queryset):
        self._run(request, queryset, "archive")


@admin.register(FAQ)
class FAQAdmin(RecordAdmin):
    list_display = ("short_question", "category", "language", "status", "review_date", "version",
                    "is_demo", "updated_at")
    search_fields = ("question", "answer", "keywords")
    ordering = ("-updated_at",)
    fieldsets = (
        (None, {"fields": ("category", "language", "question", "answer", "keywords", "priority")}),
        ("Source and dates", {"fields": ("source", "effective_date", "review_date")}),
        ("Verification (set by the workflow)", {"fields": ("status", "verified_by", "verified_date",
                                                           "published_at", "version")}),
        ("Record", {"classes": ("collapse",), "fields": ("public_id", "is_demo", "created_by",
                                                         "content_edited_by", "updated_by", "created_at", "updated_at")}),
    )

    @admin.display(description="Question")
    def short_question(self, obj):
        return obj.question[:70]


@admin.register(KnowledgeArticle)
class ArticleAdmin(RecordAdmin):
    list_display = ("title", "category", "language", "status", "review_date", "version", "is_demo", "updated_at")
    search_fields = ("title", "summary", "content")
    ordering = ("-updated_at",)
    fieldsets = (
        (None, {"fields": ("category", "language", "title", "slug", "summary", "content")}),
        ("Source and dates", {"fields": ("source", "effective_date", "review_date")}),
        ("Verification (set by the workflow)", {"fields": ("status", "verified_by", "verified_date",
                                                           "published_at", "version")}),
        ("Record", {"classes": ("collapse",), "fields": ("public_id", "is_demo", "created_by",
                                                         "content_edited_by", "updated_by", "created_at", "updated_at")}),
    )


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_active", "sort_order")
    list_filter = ("is_active",)
    search_fields = ("name", "slug")
    ordering = ("sort_order", "name")


@admin.register(KnowledgeSource)
class SourceAdmin(admin.ModelAdmin):
    list_display = ("name", "department", "reference", "updated_at")
    search_fields = ("name", "department", "reference")
    readonly_fields = ("public_id", "created_at", "updated_at")


@admin.register(KnowledgeVersion)
class VersionAdmin(admin.ModelAdmin):
    list_display = ("content_type", "object_id", "version", "changed_by", "created_at")
    list_filter = ("content_type",)
    readonly_fields = [f.name for f in KnowledgeVersion._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(KnowledgeGap)
class KnowledgeGapAdmin(admin.ModelAdmin):
    list_display = ("question", "language", "category_hint", "occurrences", "answered", "status", "last_asked")
    list_filter = ("status", "language", "category_hint")
    search_fields = ("question",)
    ordering = ("-occurrences",)
    readonly_fields = ("question", "normalized", "language", "category_hint", "occurrences", "answered",
                       "avg_confidence", "first_asked", "last_asked", "resolved_faq", "reviewed_by", "updated_at")
    fields = readonly_fields + ("status", "notes")
    actions = ["draft_faqs", "mark_under_review", "mark_ignored", "mark_resolved"]

    def has_add_permission(self, request):
        return False

    @admin.action(description="Create a draft FAQ for each selected gap")
    def draft_faqs(self, request, queryset):
        done = 0
        for gap in queryset:
            try:
                gaps.create_faq_from_gap(gap, request.user)
                done += 1
            except (ValidationError, PermissionDenied) as exc:
                self.message_user(request, f"{gap.question[:50]}: {_explain(exc)}", level=messages.ERROR)
        if done:
            self.message_user(request, f"{done} draft FAQ(s) ready in Knowledge base > FAQs.", level=messages.SUCCESS)

    def _set(self, request, queryset, status):
        for gap in queryset:
            try:
                gaps.set_status(gap, status, request.user)
            except (ValidationError, PermissionDenied) as exc:
                self.message_user(request, _explain(exc), level=messages.ERROR)

    @admin.action(description="Mark under review")
    def mark_under_review(self, request, queryset):
        self._set(request, queryset, KnowledgeGap.GapStatus.UNDER_REVIEW)

    @admin.action(description="Ignore")
    def mark_ignored(self, request, queryset):
        self._set(request, queryset, KnowledgeGap.GapStatus.IGNORED)

    @admin.action(description="Mark resolved")
    def mark_resolved(self, request, queryset):
        self._set(request, queryset, KnowledgeGap.GapStatus.RESOLVED)
