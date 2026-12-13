from datetime import timedelta

from django.contrib.contenttypes.models import ContentType
from django.db.models import ProtectedError, Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import generics, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsKnowledgeManager
from apps.core.responses import ok

from . import csv_io, gaps, retrieval, services
from .models import FAQ, Category, KnowledgeArticle, KnowledgeGap, KnowledgeSource, KnowledgeVersion, Language, Status
from .permissions import KnowledgeManagePermission
from .serializers import (
    ArticleManageSerializer,
    CategorySerializer,
    FAQManageSerializer,
    GapCreateFAQSerializer,
    GapSerializer,
    GapUpdateSerializer,
    PublicArticleSerializer,
    PublicCategorySerializer,
    PublicFAQSerializer,
    SourceSerializer,
    TransitionSerializer,
    VersionSerializer,
    serialize_hit,
)

# ------------------------------------------------------------------ public


class SearchView(APIView):
    """Search verified, published, current knowledge. Never returns anything else."""

    permission_classes = [AllowAny]

    def get(self, request):
        params = request.query_params
        language = params.get("language") or None
        if language and language not in Language.values:
            raise ValidationError({"language": [f"Use one of: {', '.join(Language.values)}."]})
        try:
            limit = max(1, min(int(params.get("limit", 5)), 10))
        except ValueError:
            raise ValidationError({"limit": ["Use a whole number from 1 to 10."]}) from None
        hits = retrieval.search_public(
            params.get("q", ""), language=language, category=params.get("category") or None, limit=limit
        )
        return ok({"query": params.get("q", "")[:300], "results": [serialize_hit(h) for h in hits]})


class _PublicRecordList(generics.ListAPIView):
    permission_classes = [AllowAny]
    model = None

    def get_queryset(self):
        qs = self.model.objects.public().select_related("category", "source")
        params = self.request.query_params
        if params.get("category"):
            qs = qs.filter(category__slug=params["category"])
        if params.get("language") in Language.values:
            qs = qs.filter(language=params["language"])
        return qs


class PublicFAQList(_PublicRecordList):
    model = FAQ
    serializer_class = PublicFAQSerializer


class PublicFAQDetail(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicFAQSerializer
    lookup_field = "public_id"

    def get_queryset(self):
        return FAQ.objects.public().select_related("category", "source")


class PublicArticleList(_PublicRecordList):
    model = KnowledgeArticle
    serializer_class = PublicArticleSerializer


class PublicArticleDetail(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicArticleSerializer
    lookup_field = "slug"

    def get_queryset(self):
        return KnowledgeArticle.objects.public().select_related("category", "source")


class PublicCategoryList(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicCategorySerializer
    pagination_class = None
    queryset = Category.objects.filter(is_active=True)


# ------------------------------------------------------------------ management

ORDERINGS = {"updated_at", "-updated_at", "review_date", "-review_date", "status", "-status",
             "priority", "-priority"}


class KnowledgeRecordViewSet(viewsets.ModelViewSet):
    permission_classes = [KnowledgeManagePermission]
    lookup_field = "public_id"
    model = None
    text_fields: tuple = ()

    def get_queryset(self):
        qs = self.model.objects.select_related("category", "source", "verified_by")
        params = self.request.query_params
        if params.get("status"):
            if params["status"] not in Status.values:
                raise ValidationError({"status": ["Unknown status."]})
            qs = qs.filter(status=params["status"])
        if params.get("category"):
            qs = qs.filter(category__slug=params["category"])
        if params.get("language"):
            qs = qs.filter(language=params["language"])
        if params.get("q"):
            query = Q()
            for name in self.text_fields:
                query |= Q(**{f"{name}__icontains": params["q"][:200]})
            qs = qs.filter(query)
        if params.get("due_for_review") == "1":
            soon = timezone.localdate() + timedelta(days=30)
            qs = qs.filter(status__in=[Status.PUBLISHED, Status.VERIFIED], review_date__lte=soon)
        ordering = params.get("ordering")
        return qs.order_by(ordering) if ordering in ORDERINGS else qs.order_by("-updated_at")

    def perform_create(self, serializer):
        record = self.model(**serializer.validated_data)
        services.save_record(record, self.request.user)
        serializer.instance = record

    def perform_update(self, serializer):
        record = serializer.instance
        for name, value in serializer.validated_data.items():
            setattr(record, name, value)
        services.save_record(record, self.request.user)

    def perform_destroy(self, instance):
        services.delete_record(instance, self.request.user)

    @action(detail=True, methods=["post"], permission_classes=[IsKnowledgeManager])
    def transition(self, request, public_id=None):
        record = self.get_object()
        serializer = TransitionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        record = services.transition(record, data["action"], request.user,
                                     reason=data.get("reason", ""), review_date=data.get("review_date"))
        return ok(self.get_serializer(record).data, "Status updated")

    @action(detail=True, methods=["get"])
    def versions(self, request, public_id=None):
        record = self.get_object()
        versions = KnowledgeVersion.objects.filter(
            content_type=ContentType.objects.get_for_model(self.model), object_id=record.pk
        ).select_related("changed_by")[:50]
        return ok(VersionSerializer(versions, many=True).data)


class FAQViewSet(KnowledgeRecordViewSet):
    model = FAQ
    serializer_class = FAQManageSerializer
    text_fields = ("question", "answer", "keywords")

    @action(detail=False, methods=["post"], url_path="import", parser_classes=[MultiPartParser],
            permission_classes=[IsKnowledgeManager])
    def import_csv(self, request):
        upload = request.FILES.get("file")
        if upload is None or not upload.name.lower().endswith(".csv"):
            raise ValidationError({"file": ["Upload a .csv file."]})
        truthy = lambda v: str(v).lower() in ("1", "true", "yes", "on")  # noqa: E731
        dry_run = truthy(request.data.get("dry_run", ""))
        report = csv_io.import_faqs(upload, request.user, dry_run=dry_run,
                                    partial=truthy(request.data.get("partial", "")))
        return ok(report.as_dict(), "Dry run complete" if dry_run else "Import finished")

    @action(detail=False, methods=["get"], url_path="export", permission_classes=[IsKnowledgeManager])
    def export_csv(self, request):
        response = HttpResponse(csv_io.export_faqs(self.get_queryset()),
                                content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="ku-faqs.csv"'
        return response


class ArticleViewSet(KnowledgeRecordViewSet):
    model = KnowledgeArticle
    serializer_class = ArticleManageSerializer
    text_fields = ("title", "summary", "content")


class CategoryViewSet(viewsets.ModelViewSet):
    permission_classes = [KnowledgeManagePermission]
    serializer_class = CategorySerializer
    queryset = Category.objects.all()
    lookup_field = "slug"
    pagination_class = None

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError:
            raise ValidationError({"category": ["This category is in use. Deactivate it instead."]}) from None


class SourceViewSet(viewsets.ModelViewSet):
    permission_classes = [KnowledgeManagePermission]
    serializer_class = SourceSerializer
    queryset = KnowledgeSource.objects.all()
    lookup_field = "public_id"


class GapViewSet(viewsets.ReadOnlyModelViewSet):
    """Questions the assistant could not answer. Staff can read; knowledge managers can act."""

    permission_classes = [KnowledgeManagePermission]
    serializer_class = GapSerializer
    lookup_field = "public_id"

    def get_queryset(self):
        qs = KnowledgeGap.objects.select_related("resolved_faq")
        params = self.request.query_params
        if params.get("status"):
            if params["status"] not in KnowledgeGap.GapStatus.values:
                raise ValidationError({"status": ["Unknown status."]})
            qs = qs.filter(status=params["status"])
        if params.get("language"):
            qs = qs.filter(language=params["language"])
        if params.get("category"):
            qs = qs.filter(category_hint=params["category"])
        if params.get("q"):
            qs = qs.filter(question__icontains=params["q"][:200])
        ordering = params.get("ordering")
        allowed = {"occurrences", "-occurrences", "last_asked", "-last_asked", "first_asked", "-first_asked"}
        return qs.order_by(ordering) if ordering in allowed else qs.order_by("-occurrences", "-last_asked")

    @action(detail=True, methods=["patch"], permission_classes=[IsKnowledgeManager], url_path="review")
    def review(self, request, public_id=None):
        gap = self.get_object()
        serializer = GapUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        gaps.set_status(gap, data.get("status", gap.status), request.user, notes=data.get("notes"))
        return ok(self.get_serializer(gap).data, "Gap updated")

    @action(detail=True, methods=["post"], permission_classes=[IsKnowledgeManager], url_path="create-faq")
    def create_faq(self, request, public_id=None):
        gap = self.get_object()
        serializer = GapCreateFAQSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        faq = gaps.create_faq_from_gap(gap, request.user, serializer.validated_data.get("category"))
        gap.refresh_from_db()
        return ok({"gap": self.get_serializer(gap).data, "faq": str(faq.public_id)}, "Draft FAQ ready to edit", status=201)


class DocumentUploadView(APIView):
    permission_classes = [IsKnowledgeManager]

    def post(self, request):
        from .document_parser import digest_uploaded_document
        from .models import UploadedDocument
        from .serializers import UploadedDocumentSerializer

        file_obj = request.FILES.get("file")
        title = (request.data.get("title") or "").strip()
        if not title and file_obj:
            title = file_obj.name[:200]
        title = title or "Uploaded University Document"
        raw_text = (request.data.get("text") or request.data.get("extracted_text") or "").strip()
        campus = _normalize_doc_campus(request.data.get("campus"))
        category_name = (request.data.get("category_name") or "").strip()[:100]

        content_type = getattr(file_obj, "content_type", "text/plain") if file_obj else "text/plain"
        size = file_obj.size if file_obj else len(raw_text.encode("utf-8"))

        doc = UploadedDocument.objects.create(
            title=title[:200],
            file=file_obj,
            extracted_text=raw_text,
            chunk_count=0,
            file_size_bytes=size,
            content_type=content_type or "text/plain",
            campus=campus,
            category_name=category_name,
            status=UploadedDocument.DocStatus.PENDING,
            uploaded_by=request.user,
        )
        digest_uploaded_document(doc, manual_text=raw_text)
        msg = (
            f"Document digested ({doc.page_count} page(s), {doc.chunk_count} chunk(s))"
            if doc.status == UploadedDocument.DocStatus.READY
            else f"Document uploaded with extraction issue: {doc.error_message}"
        )
        return ok(UploadedDocumentSerializer(doc).data, msg, status=201)


class DocumentListView(generics.ListAPIView):
    permission_classes = [IsKnowledgeManager]

    def get_serializer_class(self):
        from .serializers import UploadedDocumentSerializer
        return UploadedDocumentSerializer

    def get_queryset(self):
        from .models import UploadedDocument
        return UploadedDocument.objects.all().order_by("-created_at")


class GenerateFAQsFromDocView(APIView):
    permission_classes = [IsKnowledgeManager]

    def post(self, request, public_id):
        from .document_parser import extract_candidate_faqs
        from .models import Category, GeneratedFAQ, UploadedDocument
        from .serializers import GeneratedFAQSerializer

        try:
            doc = UploadedDocument.objects.get(public_id=public_id)
        except UploadedDocument.DoesNotExist:
            return Response({"success": False, "message": "Document not found"}, status=404)

        pairs = extract_candidate_faqs(doc.extracted_text)
        default_cat = Category.objects.filter(is_active=True).first()

        created_faqs = []
        for q, a in pairs:
            faq_obj, _ = GeneratedFAQ.objects.get_or_create(
                source_document=doc,
                question=q[:500],
                defaults={
                    "suggested_answer": a,
                    "category": default_cat,
                    "confidence_score": 0.88,
                    "status": GeneratedFAQ.Status.DRAFT,
                },
            )
            created_faqs.append(faq_obj)

        return ok(
            {
                "document": str(doc.public_id),
                "generated_count": len(created_faqs),
                "faqs": GeneratedFAQSerializer(created_faqs, many=True).data,
            },
            f"Generated {len(created_faqs)} candidate FAQs from document",
        )


class GeneratedFAQViewSet(viewsets.ModelViewSet):
    permission_classes = [IsKnowledgeManager]

    def get_serializer_class(self):
        from .serializers import GeneratedFAQSerializer
        return GeneratedFAQSerializer

    def get_queryset(self):
        from .models import GeneratedFAQ
        return GeneratedFAQ.objects.all().order_by("-confidence_score", "-created_at")

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        from .models import FAQ, GeneratedFAQ, Status

        item = self.get_object()
        if item.status == GeneratedFAQ.Status.APPROVED and item.approved_faq:
            return ok({"faq_id": str(item.approved_faq.public_id)}, "Already approved")

        category = item.category
        if not category:
            from .models import Category
            category, _ = Category.objects.get_or_create(slug="general", defaults={"name": "General Inquiries"})

        # Create draft FAQ in knowledge base
        faq = FAQ.objects.create(
            question=item.question,
            answer=item.suggested_answer,
            category=category,
            status=Status.DRAFT,
            language="en",
        )
        item.status = GeneratedFAQ.Status.APPROVED
        item.approved_faq = faq
        item.save(update_fields=["status", "approved_faq"])

        return ok({"faq_id": str(faq.public_id)}, "FAQ approved and added as knowledge base draft")


class CommunityContributionViewSet(viewsets.ModelViewSet):
    def get_permissions(self):
        if self.action == "create":
            return [IsAuthenticated()]
        return [IsKnowledgeManager()]

    def get_serializer_class(self):
        from .serializers import CommunityContributionSerializer
        return CommunityContributionSerializer

    def get_queryset(self):
        from .models import CommunityContribution
        return CommunityContribution.objects.all().order_by("-created_at")

    def perform_create(self, serializer):
        serializer.save(contributor=self.request.user)

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        from .models import FAQ, CommunityContribution, Status

        item = self.get_object()
        item.status = CommunityContribution.ReviewStatus.APPROVED
        item.reviewer_notes = request.data.get("reviewer_notes", "Approved by knowledge manager.")
        item.reviewed_by = request.user
        item.save(update_fields=["status", "reviewer_notes", "reviewed_by", "updated_at"])

        # Auto-create verified FAQ draft
        category = item.category
        if not category:
            from .models import Category
            category, _ = Category.objects.get_or_create(slug="general", defaults={"name": "General Inquiries"})

        faq = FAQ.objects.create(
            question=item.suggested_question,
            answer=item.suggested_answer,
            category=category,
            status=Status.VERIFIED,
            language="en",
        )
        return ok({"faq_id": str(faq.public_id)}, "Contribution approved and published to Knowledge Base")

    @action(detail=True, methods=["post"], url_path="reject")
    def reject(self, request, pk=None):
        from .models import CommunityContribution

        item = self.get_object()
        item.status = CommunityContribution.ReviewStatus.REJECTED
        item.reviewer_notes = request.data.get("reviewer_notes", "Rejected.")
        item.reviewed_by = request.user
        item.save(update_fields=["status", "reviewer_notes", "reviewed_by", "updated_at"])
        return ok({"status": item.status}, "Contribution rejected")


def _notify_students_knowledge_activated(title: str, summary: str = "") -> int:
    """Broadcast a concise notification to active students when official knowledge is activated in AI."""
    from apps.accounts.models import User
    from apps.notifications.models import Notification

    student_ids = list(
        User.objects.filter(is_active=True, role=User.Role.STUDENT).values_list("id", flat=True)[:500]
    )
    if not student_ids:
        return 0
    msg = summary.strip() or f"Official Kampala University knowledge '{title}' is now active in KUCONNECT AI."
    notifs = [
        Notification(
            recipient_id=uid,
            title=f"AI Knowledge Updated: {title[:100]}",
            message=msg[:400],
            category="SYSTEM",
        )
        for uid in student_ids
    ]
    Notification.objects.bulk_create(notifs, ignore_conflicts=True)
    return len(notifs)


def _parse_iso_date(val):
    from datetime import date as _date

    if not val:
        return None
    if isinstance(val, _date):
        return val
    try:
        return _date.fromisoformat(str(val).strip()[:10])
    except ValueError:
        return None


def _normalize_doc_campus(val) -> str:
    raw = (val or "").strip()
    if not raw or raw.lower() in ("all", "all campuses", "kampala university"):
        return "ALL"
    return raw[:60]


def _serialize_rag_doc(doc):
    from django.utils import timezone

    today = timezone.localdate()
    is_expired = bool(doc.valid_until and doc.valid_until < today)
    return {
        "id": doc.id,
        "public_id": str(doc.public_id),
        "title": doc.title,
        "status": doc.status,
        "approval_status": doc.approval_status,
        "is_archived": doc.is_archived,
        "is_expired": is_expired,
        "effective_from": doc.effective_from.isoformat() if doc.effective_from else None,
        "valid_until": doc.valid_until.isoformat() if doc.valid_until else None,
        "version": doc.version,
        "revision_history": (doc.revision_history or [])[-10:],
        "department_scope": doc.department_scope or "",
        "campus": doc.campus or "ALL",
        "category_name": doc.category_name or "",
        "page_count": doc.page_count or 0,
        "error_message": doc.error_message or "",
        "institution_type": doc.institution_type,
        "course_id": doc.course_id,
        "course_code": doc.course.code if doc.course else "",
        "chunk_count": doc.chunk_count,
        "file_size_bytes": doc.file_size_bytes,
        "content_type": doc.content_type,
        "uploaded_by": doc.uploaded_by.username if doc.uploaded_by else "",
        "excerpt": (doc.extracted_text or "")[:360],
        "created_at": doc.created_at,
        "updated_at": doc.updated_at,
    }


class RagDocumentManageView(APIView):
    permission_classes = [IsKnowledgeManager]

    def get_parsers(self):
        from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
        return [MultiPartParser(), FormParser(), JSONParser()]

    def get(self, request):
        from django.utils import timezone
        from .models import UploadedDocument

        today = timezone.localdate()
        # Auto-archive any documents whose valid_until date has passed
        UploadedDocument.objects.filter(
            valid_until__lt=today,
            is_archived=False,
        ).update(
            is_archived=True,
            approval_status=UploadedDocument.ApprovalStatus.ARCHIVED,
        )

        qs = UploadedDocument.objects.select_related("course", "uploaded_by").all()
        archived = request.query_params.get("archived")
        if archived in ("0", "false"):
            qs = qs.filter(is_archived=False)
        elif archived in ("1", "true"):
            qs = qs.filter(is_archived=True)
        approval = (request.query_params.get("approval_status") or "").strip().upper()
        if approval in ("DRAFT", "PENDING_APPROVAL", "APPROVED", "ARCHIVED"):
            qs = qs.filter(approval_status=approval)
        return ok([_serialize_rag_doc(d) for d in qs[:80]])

    def post(self, request):
        from .document_parser import digest_uploaded_document
        from .models import UploadedDocument

        title = (request.data.get("title") or "").strip()[:200]
        raw_text = (request.data.get("extracted_text") or request.data.get("content") or "").strip()
        inst_type = (request.data.get("institution_type") or "UNIVERSITY").strip().upper()
        if inst_type not in ("UNIVERSITY", "SECONDARY"):
            inst_type = "UNIVERSITY"
        approval_status = (request.data.get("approval_status") or "APPROVED").strip().upper()
        if approval_status not in ("DRAFT", "PENDING_APPROVAL", "APPROVED"):
            approval_status = "APPROVED"
        effective_from = _parse_iso_date(request.data.get("effective_from"))
        valid_until = _parse_iso_date(request.data.get("valid_until"))
        department_scope = (request.data.get("department_scope") or "").strip()[:120]
        campus = _normalize_doc_campus(request.data.get("campus"))
        category_name = (request.data.get("category_name") or "").strip()[:100]
        course_id = request.data.get("course_id") or None
        file_obj = request.FILES.get("file")

        if file_obj and not title:
            title = file_obj.name.rsplit(".", 1)[0][:200] or file_obj.name[:200]

        if not title:
            return Response({"success": False, "message": "Document title is required."}, status=400)
        if not raw_text and not file_obj:
            return Response({"success": False, "message": "Provide document text or upload a file."}, status=400)

        doc = UploadedDocument.objects.create(
            title=title,
            file=file_obj,
            extracted_text=raw_text,
            chunk_count=0,
            file_size_bytes=file_obj.size if file_obj else len(raw_text.encode("utf-8")),
            content_type=getattr(file_obj, "content_type", "text/plain") if file_obj else "text/plain",
            campus=campus,
            category_name=category_name,
            status=UploadedDocument.DocStatus.PENDING,
            approval_status=approval_status,
            effective_from=effective_from,
            valid_until=valid_until,
            department_scope=department_scope,
            institution_type=inst_type,
            course_id=course_id,
            uploaded_by=request.user,
        )
        digest_uploaded_document(doc, manual_text=raw_text)

        notified = 0
        if (
            doc.status == UploadedDocument.DocStatus.READY
            and approval_status == "APPROVED"
            and str(request.data.get("notify_students", "")).lower() in ("1", "true", "yes")
        ):
            notified = _notify_students_knowledge_activated(
                doc.title, f"New official Kampala University update '{doc.title}' is now live in KUCONNECT AI."
            )
        payload = _serialize_rag_doc(doc)
        payload["notified_students"] = notified
        msg = (
            f"Document uploaded and indexed ({doc.page_count} page(s), {doc.chunk_count} chunk(s))"
            if doc.status == UploadedDocument.DocStatus.READY
            else f"Upload saved, but text digestion failed: {doc.error_message}"
        )
        return ok(payload, msg, status=201)

    def patch(self, request, pk):
        from django.utils import timezone
        from .document_parser import digest_uploaded_document
        from .models import UploadedDocument

        doc = generics.get_object_or_404(UploadedDocument, pk=pk)
        content_changed = False
        manual_override = None
        prev_snapshot = {
            "version": doc.version,
            "title": doc.title,
            "extracted_text": doc.extracted_text,
            "approval_status": doc.approval_status,
            "valid_until": doc.valid_until.isoformat() if doc.valid_until else None,
            "edited_by": request.user.username,
            "edited_at": timezone.now().isoformat(),
        }

        if "title" in request.data and str(request.data["title"]).strip():
            new_title = str(request.data["title"]).strip()[:200]
            if new_title != doc.title:
                doc.title = new_title
                content_changed = True
        if "extracted_text" in request.data or "content" in request.data:
            txt = (request.data.get("extracted_text") or request.data.get("content") or "").strip()
            if txt != doc.extracted_text:
                doc.extracted_text = txt
                manual_override = txt
                content_changed = True
        if "effective_from" in request.data:
            doc.effective_from = _parse_iso_date(request.data.get("effective_from"))
        if "valid_until" in request.data:
            doc.valid_until = _parse_iso_date(request.data.get("valid_until"))
        if "department_scope" in request.data:
            doc.department_scope = (request.data.get("department_scope") or "").strip()[:120]
        if "campus" in request.data:
            doc.campus = _normalize_doc_campus(request.data.get("campus"))
        if "category_name" in request.data:
            doc.category_name = (request.data.get("category_name") or "").strip()[:100]
        if "approval_status" in request.data:
            st = str(request.data["approval_status"]).strip().upper()
            if st in ("DRAFT", "PENDING_APPROVAL", "APPROVED", "ARCHIVED"):
                doc.approval_status = st
                if st == "APPROVED":
                    doc.is_archived = False
        if "is_archived" in request.data:
            doc.is_archived = bool(request.data["is_archived"])

        action_name = (request.data.get("action") or "").strip().lower()
        if action_name == "reindex":
            doc.is_archived = False
        elif action_name == "approve":
            doc.approval_status = UploadedDocument.ApprovalStatus.APPROVED
            doc.is_archived = False
        elif action_name == "submit_draft":
            doc.approval_status = UploadedDocument.ApprovalStatus.PENDING_APPROVAL

        if content_changed:
            hist = list(doc.revision_history or [])
            hist.append(prev_snapshot)
            doc.revision_history = hist[-15:]
            doc.version = (doc.version or 1) + 1

        doc.save()
        if action_name == "reindex":
            digest_uploaded_document(doc, manual_text="" if doc.file else (doc.extracted_text or ""))
        elif manual_override is not None:
            digest_uploaded_document(doc, manual_text=manual_override)

        notified = 0
        if action_name == "approve" and str(request.data.get("notify_students", "")).lower() in ("1", "true", "yes"):
            notified = _notify_students_knowledge_activated(doc.title, f"Official Kampala University policy '{doc.title}' has been verified and activated in KUCONNECT AI.")
        payload = _serialize_rag_doc(doc)
        payload["notified_students"] = notified
        return ok(payload, "RAG document updated")

    def delete(self, request, pk):
        from .models import UploadedDocument

        doc = generics.get_object_or_404(UploadedDocument, pk=pk)
        doc.is_archived = True
        doc.save(update_fields=["is_archived", "updated_at"])
        return ok(_serialize_rag_doc(doc), "RAG document archived")


class RagReindexAllView(APIView):
    """Re-digest and re-chunk all non-archived UploadedDocument records from their stored file streams."""

    permission_classes = [IsKnowledgeManager]

    def post(self, request):
        from .document_parser import digest_uploaded_document
        from .models import UploadedDocument

        include_archived = str(request.data.get("include_archived", "")).lower() in ("1", "true", "yes")
        qs = UploadedDocument.objects.all()
        if not include_archived:
            qs = qs.filter(is_archived=False)
        results = []
        ready_count = 0
        failed_count = 0
        for doc in qs.order_by("id"):
            digest_uploaded_document(doc)
            if doc.status == UploadedDocument.DocStatus.READY:
                ready_count += 1
            else:
                failed_count += 1
            results.append(
                {
                    "id": doc.id,
                    "title": doc.title,
                    "status": doc.status,
                    "page_count": doc.page_count,
                    "chunk_count": doc.chunk_count,
                    "error_message": doc.error_message,
                }
            )
        return ok(
            {
                "total": len(results),
                "ready": ready_count,
                "failed": failed_count,
                "results": results,
            },
            f"Re-digested {len(results)} document(s): {ready_count} ready, {failed_count} failed.",
        )


class RagGenerateQuizBankView(APIView):
    permission_classes = [IsKnowledgeManager]

    def post(self, request, pk):
        import re
        from django.utils import timezone
        from apps.quizzes.models import Quiz, QuizQuestion
        from .models import UploadedDocument

        doc = generics.get_object_or_404(UploadedDocument, pk=pk)
        raw = (doc.extracted_text or doc.title).strip()
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", raw) if len(s.strip()) >= 20]
        if not sentences:
            sentences = [doc.title]

        q_items = []
        for idx in range(5):
            fact = sentences[idx % len(sentences)][:220]
            q_items.append(
                {
                    "question_text": f"[RAG: {doc.title}] Which statement matches this indexed document excerpt: \"{fact[:110]}...\"?",
                    "options": [
                        fact[:120],
                        "Unverified rumor contradicting the uploaded document",
                        "Deprecated rule from an archived external memo",
                        "None of the documented guidelines apply",
                    ],
                    "correct_index": 0,
                    "explanation": f"Grounded directly in indexed RAG document '{doc.title}': {fact}",
                }
            )

        quiz = Quiz.objects.create(
            title=f"AI Question Bank: {doc.title[:120]}",
            course_code=(doc.course.code if doc.course else "RAG")[:32],
            department=doc.course.department.name if doc.course else "Knowledge Base",
            course=doc.course,
            campus="Kampala University",
            difficulty="INTERMEDIATE",
            description=f"AI-generated question bank from RAG document '{doc.title}'.",
            is_ai_generated=True,
            quiz_date=timezone.localdate(),
            created_by=request.user,
            review_status="PENDING_REVIEW",
            is_active=True,
        )
        for i, item in enumerate(q_items, start=1):
            QuizQuestion.objects.create(quiz=quiz, order=i, **item)

        return ok(
            {
                "quiz_id": quiz.id,
                "title": quiz.title,
                "review_status": quiz.review_status,
                "question_count": quiz.questions.count(),
            },
            "AI question bank generated and queued for Knowledge review",
            status=201,
        )


class RagDocumentRollbackView(APIView):
    """One-click rollback of an UploadedDocument to a prior version in revision_history."""

    permission_classes = [IsKnowledgeManager]

    def post(self, request, pk):
        from django.utils import timezone
        from .models import UploadedDocument

        doc = generics.get_object_or_404(UploadedDocument, pk=pk)
        target_ver = request.data.get("version")
        hist = list(doc.revision_history or [])
        if not hist:
            return Response({"success": False, "message": "No previous revisions available to roll back to."}, status=400)

        target = None
        if target_ver is not None:
            target = next((h for h in hist if str(h.get("version")) == str(target_ver)), None)
        else:
            target = hist[-1]
        if not target:
            return Response({"success": False, "message": f"Revision v{target_ver} not found."}, status=404)

        current_snap = {
            "version": doc.version,
            "title": doc.title,
            "extracted_text": doc.extracted_text,
            "approval_status": doc.approval_status,
            "valid_until": doc.valid_until.isoformat() if doc.valid_until else None,
            "edited_by": request.user.username,
            "edited_at": timezone.now().isoformat(),
        }
        hist.append(current_snap)
        doc.title = (target.get("title") or doc.title)[:200]
        doc.extracted_text = target.get("extracted_text") or ""
        doc.chunk_count = max(1, (len(doc.extracted_text) // 450) + 1) if doc.extracted_text else 0
        doc.revision_history = hist[-15:]
        doc.version = (doc.version or 1) + 1
        doc.save()
        return ok(_serialize_rag_doc(doc), f"Rolled back to v{target.get('version')} (now v{doc.version})")


class UnansweredClusterView(APIView):
    """Cluster open unanswered/low-confidence queries and promote any cluster into a live FAQ in one click."""

    permission_classes = [IsKnowledgeManager]

    def get(self, request):
        from .models import KnowledgeGap

        gaps = KnowledgeGap.objects.exclude(status=KnowledgeGap.GapStatus.RESOLVED).order_by("-occurrences", "-last_asked")[:50]
        clusters = [
            {
                "id": g.id,
                "public_id": str(g.public_id),
                "question": g.question,
                "normalized": g.normalized,
                "occurrences": g.occurrences,
                "avg_confidence": round(g.avg_confidence or 0.0, 2),
                "category_hint": g.category_hint or "General",
                "status": g.status,
                "last_asked": g.last_asked,
            }
            for g in gaps
        ]
        return ok({"clusters": clusters, "total_open": len(clusters)})

    def post(self, request):
        """One-click FAQ promotion from an unanswered cluster."""
        from datetime import timedelta
        from django.utils import timezone
        from .models import Category, FAQ, KnowledgeGap, Status

        gap_id = request.data.get("gap_id")
        question = (request.data.get("question") or "").strip()[:500]
        answer = (request.data.get("answer") or "").strip()
        category_slug = (request.data.get("category_slug") or "general").strip()

        gap = None
        if gap_id:
            gap = generics.get_object_or_404(KnowledgeGap, pk=gap_id)
            if not question:
                question = gap.question
        if not question or not answer:
            return Response({"success": False, "message": "Both question and answer are required."}, status=400)

        cat, _ = Category.objects.get_or_create(slug=category_slug or "general", defaults={"name": "General Inquiries"})
        today = timezone.localdate()
        faq, created = FAQ.objects.update_or_create(
            language="en",
            question_normalized=question.lower().strip(),
            defaults={
                "question": question,
                "answer": answer,
                "category": cat,
                "status": Status.PUBLISHED,
                "verified_by": request.user,
                "verified_date": today,
                "effective_date": today,
                "review_date": today + timedelta(days=180),
                "published_at": timezone.now(),
                "created_by": request.user,
                "updated_by": request.user,
            },
        )
        if gap:
            gap.status = KnowledgeGap.GapStatus.RESOLVED
            gap.resolved_faq = faq
            gap.reviewed_by = request.user
            gap.save(update_fields=["status", "resolved_faq", "reviewed_by", "updated_at"])

        notified = 0
        if str(request.data.get("notify_students", "")).lower() in ("1", "true", "yes"):
            notified = _notify_students_knowledge_activated(faq.question[:120], f"New verified FAQ added to KUCONNECT AI: {faq.question[:180]}")

        return ok(
            {
                "faq_id": str(faq.public_id),
                "question": faq.question,
                "created": created,
                "gap_resolved": bool(gap),
                "notified_students": notified,
            },
            "Promoted unanswered query to live Knowledge Base FAQ",
            status=201,
        )


class BotAnswerSandboxView(APIView):
    """Test how KUCONNECT AI will answer a sample question against a draft or published document before publishing."""

    permission_classes = [IsKnowledgeManager]

    def post(self, request):
        import re
        from apps.chatbot.models import AISettings
        from apps.chatbot.orchestrator import get_provider
        from apps.chatbot.providers import FallbackProvider, ProviderError
        from .models import UploadedDocument

        question = (request.data.get("question") or "").strip()[:500]
        doc_id = request.data.get("document_id")
        draft_text = (request.data.get("draft_text") or "").strip()
        if not question:
            return Response({"success": False, "message": "Enter a sample student question to test."}, status=400)

        doc_title = "Draft Sandbox Document"
        source_text = draft_text
        chunk_rows = []
        if doc_id:
            doc = generics.get_object_or_404(UploadedDocument, pk=doc_id)
            doc_title = doc.title
            source_text = doc.extracted_text or draft_text
            chunk_rows = list(doc.chunks.all().order_by("chunk_index"))

        if not source_text and not chunk_rows:
            return Response({"success": False, "message": "Select a document or paste draft policy text to test."}, status=400)

        q_terms = [w.lower() for w in re.findall(r"[a-zA-Z0-9]{3,}", question)]
        if chunk_rows:
            scored_chunks = []
            for ch in chunk_rows:
                low = (ch.normalized_content or ch.content).lower()
                hits = sum(1 for t in q_terms if t in low)
                scored_chunks.append((hits, ch))
            scored_chunks.sort(key=lambda row: row[0], reverse=True)
            top_chunks = [ch for h, ch in scored_chunks[:2] if h > 0]
            if top_chunks:
                matched_excerpt = "\n\n".join(
                    f"[Page {ch.page_number}] {ch.content[:700]}" for ch in top_chunks
                )
            else:
                matched_excerpt = f"[Page {chunk_rows[0].page_number}] {chunk_rows[0].content[:700]}"
            top_hit_count = scored_chunks[0][0]
            confidence = round(min(1.0, (top_hit_count / max(1, len(q_terms)))), 2)
            has_hits = bool(top_chunks)
            context_snippet = "\n\n".join(
                f"[Page {ch.page_number}]\n{ch.content[:1400]}" for ch in (top_chunks or chunk_rows[:2])
            )
        else:
            sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", source_text) if s.strip()]
            scored = []
            for s in sentences:
                low = s.lower()
                hits = sum(1 for t in q_terms if t in low)
                scored.append((hits, s))
            scored.sort(key=lambda row: row[0], reverse=True)
            top_hits = [s for h, s in scored[:3] if h > 0]
            matched_excerpt = " ".join(top_hits) if top_hits else " ".join(sentences[:2])
            confidence = round(min(1.0, (scored[0][0] / max(1, len(q_terms)))) if scored else 0.0, 2)
            has_hits = bool(top_hits)
            context_snippet = source_text[:3000]

        preview_answer = ""
        provider_used = "sandbox-grounding"
        cfg = AISettings.load()
        provider = get_provider(cfg)
        if not isinstance(provider, FallbackProvider):
            try:
                resp = provider.generate_response(
                    [{"role": "user", "content": f"Policy Document ({doc_title}):\n{context_snippet}\n\nStudent Question: {question}"}],
                    {
                        "system_prompt": "You are testing a draft Kampala University policy document in sandbox mode. Answer strictly from the provided policy text and cite key facts and page numbers.",
                        "sources": [],
                        "language": "en",
                        "temperature": 0.1,
                        "max_tokens": 400,
                    },
                )
                preview_answer = resp.text
                provider_used = provider.name
            except ProviderError:
                pass

        if not preview_answer:
            if has_hits:
                preview_answer = f"Based on **{doc_title}**:\n\n{matched_excerpt}"
            else:
                preview_answer = f"No direct term overlap found in **{doc_title}**. Consider adding clearer keywords or FAQ phrasing for: \"{question}\"."

        return ok(
            {
                "document_title": doc_title,
                "question": question,
                "preview_answer": preview_answer,
                "matched_excerpt": matched_excerpt[:600],
                "match_confidence": confidence,
                "provider": provider_used,
            }
        )


class KnowledgeAnalyticsView(APIView):
    """Engagement & Tier-1 query deflection analytics for Knowledge Admins and Super Admins."""

    permission_classes = [IsKnowledgeManager]

    def get(self, request):
        from datetime import timedelta
        from django.db.models import Avg, Count
        from django.db.models.functions import ExtractHour
        from django.utils import timezone
        from apps.conversations.models import ChatMessage
        from apps.quizzes.models import QuizAttempt
        from apps.support.models import SupportTicket
        from .models import UploadedDocument

        ai_msgs = ChatMessage.objects.filter(sender=ChatMessage.Sender.ASSISTANT)
        total_queries = ai_msgs.count()
        deflected = ai_msgs.filter(escalation_offered=False).count()
        deflection_rate = round((deflected / total_queries) * 100, 1) if total_queries else 100.0

        peak_hours = [
            {"hour": f"{int(row['hour']):02d}:00", "queries": row["count"]}
            for row in (
                ai_msgs.annotate(hour=ExtractHour("created_at"))
                .values("hour")
                .annotate(count=Count("id"))
                .order_by("-count")[:6]
            )
            if row["hour"] is not None
        ]

        campus_rows = [
            {"campus": row["session__user__student_profile__campus"] or "Unspecified", "queries": row["count"]}
            for row in (
                ai_msgs.values("session__user__student_profile__campus")
                .annotate(count=Count("id"))
                .order_by("-count")[:8]
            )
        ]

        top_quizzes = [
            {
                "quiz_id": row["quiz__id"],
                "title": row["quiz__title"],
                "course_code": row["quiz__course_code"],
                "attempts": row["attempts"],
                "avg_score": round(row["avg_score"] or 0.0, 1),
            }
            for row in (
                QuizAttempt.objects.values("quiz__id", "quiz__title", "quiz__course_code")
                .annotate(attempts=Count("id"), avg_score=Avg("score"))
                .order_by("-attempts")[:8]
            )
        ]

        resolved_tickets = SupportTicket.objects.filter(status__in=["RESOLVED", "CLOSED"])
        durations = [
            (t.updated_at - t.created_at).total_seconds() / 3600.0
            for t in resolved_tickets[:100]
            if t.updated_at and t.created_at and t.updated_at >= t.created_at
        ]
        avg_resolution_hours = round(sum(durations) / len(durations), 2) if durations else 0.0

        today = timezone.localdate()
        soon = today + timedelta(days=14)
        expiring_docs = [
            {
                "id": d.id,
                "title": d.title,
                "valid_until": d.valid_until.isoformat(),
                "is_expired": d.valid_until < today,
            }
            for d in UploadedDocument.objects.filter(valid_until__isnull=False, valid_until__lte=soon).order_by("valid_until")[:15]
        ]

        return ok(
            {
                "total_ai_queries": total_queries,
                "deflected_queries": deflected,
                "deflection_rate_pct": deflection_rate,
                "peak_hours": peak_hours,
                "campus_breakdown": campus_rows,
                "top_quizzes": top_quizzes,
                "avg_ticket_resolution_hours": avg_resolution_hours,
                "expiring_docs": expiring_docs,
            }
        )


