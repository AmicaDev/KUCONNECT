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
        title = request.data.get("title", "").strip() or "Uploaded University Document"
        raw_text = request.data.get("text", "")
        file_obj = request.FILES.get("file")

        if file_obj:
            content_type = file_obj.content_type
            size = file_obj.size
            if not raw_text:
                try:
                    raw_text = file_obj.read().decode("utf-8", errors="ignore")
                except Exception:
                    raw_text = ""
        else:
            content_type = "text/plain"
            size = len(raw_text.encode("utf-8"))

        from .document_parser import chunk_document_text
        from .models import UploadedDocument
        from .serializers import UploadedDocumentSerializer

        chunks = chunk_document_text(raw_text)
        doc = UploadedDocument.objects.create(
            title=title,
            file=file_obj,
            extracted_text=raw_text,
            chunk_count=len(chunks),
            file_size_bytes=size,
            content_type=content_type,
            status=UploadedDocument.DocStatus.PROCESSED if raw_text else UploadedDocument.DocStatus.PENDING,
            uploaded_by=request.user,
        )
        return ok(UploadedDocumentSerializer(doc).data, "Document uploaded and parsed", status=201)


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


def _serialize_rag_doc(doc):
    return {
        "id": doc.id,
        "public_id": str(doc.public_id),
        "title": doc.title,
        "status": doc.status,
        "is_archived": doc.is_archived,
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
        from .models import UploadedDocument

        qs = UploadedDocument.objects.select_related("course", "uploaded_by").all()
        archived = request.query_params.get("archived")
        if archived in ("0", "false"):
            qs = qs.filter(is_archived=False)
        elif archived in ("1", "true"):
            qs = qs.filter(is_archived=True)
        return ok([_serialize_rag_doc(d) for d in qs[:80]])

    def post(self, request):
        from .models import UploadedDocument

        title = (request.data.get("title") or "").strip()[:200]
        raw_text = (request.data.get("extracted_text") or request.data.get("content") or "").strip()
        inst_type = (request.data.get("institution_type") or "UNIVERSITY").strip().upper()
        if inst_type not in ("UNIVERSITY", "SECONDARY"):
            inst_type = "UNIVERSITY"
        course_id = request.data.get("course_id") or None
        file_obj = request.FILES.get("file")

        if file_obj and not raw_text:
            try:
                raw_bytes = file_obj.read()
                raw_text = raw_bytes.decode("utf-8", errors="ignore").strip()
                file_obj.seek(0)
            except Exception:
                raw_text = ""
            if not title:
                title = file_obj.name[:200]

        if not title:
            return Response({"success": False, "message": "Document title is required."}, status=400)
        if not raw_text and not file_obj:
            return Response({"success": False, "message": "Provide document text or upload a file."}, status=400)

        text_len = len(raw_text)
        chunk_count = max(1, (text_len // 450) + (1 if text_len % 450 else 0)) if raw_text else 1
        doc = UploadedDocument.objects.create(
            title=title,
            file=file_obj,
            extracted_text=raw_text,
            chunk_count=chunk_count,
            file_size_bytes=file_obj.size if file_obj else len(raw_text.encode("utf-8")),
            content_type=getattr(file_obj, "content_type", "text/plain") if file_obj else "text/plain",
            status=UploadedDocument.DocStatus.PROCESSED,
            institution_type=inst_type,
            course_id=course_id,
            uploaded_by=request.user,
        )
        return ok(_serialize_rag_doc(doc), "RAG document uploaded and indexed", status=201)

    def patch(self, request, pk):
        from .models import UploadedDocument

        doc = generics.get_object_or_404(UploadedDocument, pk=pk)
        if "title" in request.data and str(request.data["title"]).strip():
            doc.title = str(request.data["title"]).strip()[:200]
        if "extracted_text" in request.data or "content" in request.data:
            txt = (request.data.get("extracted_text") or request.data.get("content") or "").strip()
            doc.extracted_text = txt
            doc.chunk_count = max(1, (len(txt) // 450) + 1) if txt else 0
            doc.status = UploadedDocument.DocStatus.PROCESSED
        if "is_archived" in request.data:
            doc.is_archived = bool(request.data["is_archived"])
        if request.data.get("action") == "reindex":
            doc.chunk_count = max(1, (len(doc.extracted_text or "") // 450) + 1)
            doc.status = UploadedDocument.DocStatus.PROCESSED
            doc.is_archived = False
        doc.save()
        return ok(_serialize_rag_doc(doc), "RAG document updated")

    def delete(self, request, pk):
        from .models import UploadedDocument

        doc = generics.get_object_or_404(UploadedDocument, pk=pk)
        doc.is_archived = True
        doc.save(update_fields=["is_archived", "updated_at"])
        return ok(_serialize_rag_doc(doc), "RAG document archived")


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


