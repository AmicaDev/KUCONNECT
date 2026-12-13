from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import FAQ, Category, KnowledgeArticle, KnowledgeGap, KnowledgeSource, KnowledgeVersion, Language, Status

# ------------------------------------------------------------------ public (no internal ids)


class PublicCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("name", "slug", "description")


class PublicSourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = KnowledgeSource
        fields = ("name", "department", "reference")


class _PublicBase(serializers.ModelSerializer):
    category = PublicCategorySerializer(read_only=True)
    source = PublicSourceSerializer(read_only=True)
    status_label = serializers.SerializerMethodField()

    def get_status_label(self, obj) -> str:
        return "Verified"  # only verified, published records are ever served publicly


class PublicFAQSerializer(_PublicBase):
    class Meta:
        model = FAQ
        fields = ("public_id", "question", "answer", "category", "source", "language",
                  "verified_date", "effective_date", "updated_at", "status_label")


class PublicArticleSerializer(_PublicBase):
    class Meta:
        model = KnowledgeArticle
        fields = ("public_id", "slug", "title", "summary", "content", "category", "source", "language",
                  "verified_date", "effective_date", "updated_at", "status_label")


def serialize_hit(hit) -> dict:
    record = hit.record
    is_faq = hit.kind == "faq"
    snippet = record.summary or record.content[:280]
    return {
        "kind": hit.kind,
        "public_id": str(record.public_id),
        "slug": None if is_faq else record.slug,
        "title": record.question if is_faq else record.title,
        "text": record.answer if is_faq else snippet,
        "category": PublicCategorySerializer(record.category).data,
        "source": PublicSourceSerializer(record.source).data if record.source_id else None,
        "language": record.language,
        "verified_date": record.verified_date,
        "status_label": "Verified",
        "exact_match": hit.strict,
    }


# ------------------------------------------------------------------ management


class SourceField(serializers.SlugRelatedField):
    """Look sources up by public_id; a malformed id is a 400, not a server error."""

    def to_internal_value(self, data):
        try:
            return super().to_internal_value(data)
        except DjangoValidationError:
            self.fail("invalid")


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("name", "slug", "description", "sort_order", "is_active")
        read_only_fields = ("slug",)


class SourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = KnowledgeSource
        fields = ("public_id", "name", "department", "reference", "url", "created_at", "updated_at")
        read_only_fields = ("public_id", "created_at", "updated_at")


class _ManageBase(serializers.ModelSerializer):
    category = serializers.SlugRelatedField(
        slug_field="slug", queryset=Category.objects.filter(is_active=True)
    )
    source = SourceField(slug_field="public_id", queryset=KnowledgeSource.objects.all(),
                         required=False, allow_null=True)
    verified_by = serializers.SlugRelatedField(slug_field="username", read_only=True)
    content_edited_by = serializers.SlugRelatedField(slug_field="username", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    COMMON = ("public_id", "category", "source", "language", "status", "status_label", "verified_by",
              "content_edited_by", "verified_date", "effective_date", "review_date", "version", "published_at", "is_demo",
              "created_at", "updated_at")
    READ_ONLY = ("public_id", "status", "status_label", "verified_by", "content_edited_by", "verified_date", "version",
                 "published_at", "is_demo", "created_at", "updated_at")

    def validate(self, attrs):
        effective = attrs.get("effective_date", getattr(self.instance, "effective_date", None))
        review = attrs.get("review_date", getattr(self.instance, "review_date", None))
        if effective and review and review < effective:
            raise serializers.ValidationError({"review_date": ["Review date cannot be before the effective date."]})
        return attrs


class FAQManageSerializer(_ManageBase):
    class Meta:
        model = FAQ
        fields = ("question", "answer", "keywords", "priority") + _ManageBase.COMMON
        read_only_fields = _ManageBase.READ_ONLY


class ArticleManageSerializer(_ManageBase):
    class Meta:
        model = KnowledgeArticle
        fields = ("title", "slug", "summary", "content") + _ManageBase.COMMON
        read_only_fields = _ManageBase.READ_ONLY + ("slug",)


class TransitionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=["submit", "reject", "verify", "publish", "unpublish",
                                              "reopen", "archive", "restore"])
    reason = serializers.CharField(required=False, allow_blank=True, max_length=255)
    review_date = serializers.DateField(required=False)


class VersionSerializer(serializers.ModelSerializer):
    changed_by = serializers.SlugRelatedField(slug_field="username", read_only=True)

    class Meta:
        model = KnowledgeVersion
        fields = ("version", "snapshot", "change_note", "changed_by", "created_at")


class GapSerializer(serializers.ModelSerializer):
    faq = serializers.SerializerMethodField()
    suggested_action = serializers.SerializerMethodField()
    avg_confidence = serializers.SerializerMethodField()

    class Meta:
        model = KnowledgeGap
        fields = ("public_id", "question", "language", "category_hint", "occurrences", "answered",
                  "avg_confidence", "first_asked", "last_asked", "status", "notes", "faq", "suggested_action")
        read_only_fields = fields

    def get_faq(self, obj):
        return str(obj.resolved_faq.public_id) if obj.resolved_faq_id else None

    def get_avg_confidence(self, obj) -> float:
        return round(obj.avg_confidence, 2)

    def get_suggested_action(self, obj) -> str:
        if obj.status == KnowledgeGap.GapStatus.NEW:
            return "Create a verified FAQ for this question"
        if obj.status == KnowledgeGap.GapStatus.UNDER_REVIEW:
            return "Finish, verify and publish the drafted FAQ"
        return ""


class GapUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=KnowledgeGap.GapStatus.choices, required=False)
    notes = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class GapCreateFAQSerializer(serializers.Serializer):
    category = serializers.SlugField(required=False)


class UploadedDocumentSerializer(serializers.ModelSerializer):
    chunks_indexed = serializers.IntegerField(source="chunk_count", read_only=True)

    class Meta:
        from .models import UploadedDocument
        model = UploadedDocument
        fields = (
            "id",
            "public_id",
            "title",
            "file",
            "extracted_text",
            "chunk_count",
            "chunks_indexed",
            "page_count",
            "file_size_bytes",
            "content_type",
            "campus",
            "category_name",
            "error_message",
            "status",
            "approval_status",
            "is_archived",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "public_id",
            "chunk_count",
            "chunks_indexed",
            "page_count",
            "file_size_bytes",
            "error_message",
            "status",
            "created_at",
            "updated_at",
        )


class GeneratedFAQSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True, allow_null=True)

    class Meta:
        from .models import GeneratedFAQ
        model = GeneratedFAQ
        fields = (
            "id",
            "question",
            "suggested_answer",
            "category",
            "category_name",
            "confidence_score",
            "status",
            "source_document",
            "source_gap",
            "approved_faq",
            "created_at",
        )
        read_only_fields = ("id", "created_at")


class CommunityContributionSerializer(serializers.ModelSerializer):
    contributor_username = serializers.CharField(source="contributor.username", read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True, allow_null=True)

    class Meta:
        from .models import CommunityContribution
        model = CommunityContribution
        fields = (
            "id",
            "contributor_username",
            "title",
            "category",
            "category_name",
            "suggested_question",
            "suggested_answer",
            "consent_given",
            "status",
            "reviewer_notes",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "contributor_username", "status", "reviewer_notes", "created_at", "updated_at")

    def validate_consent_given(self, value):
        if not value:
            raise serializers.ValidationError(
                "Explicit consent is required under Uganda Data Protection and Privacy Act 2019."
            )
        return value


__all__ = ["Language", "Status"]
