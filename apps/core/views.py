import logging

from django.conf import settings
from django.core.cache import cache
from django.db import connection
from django.http import HttpResponseNotFound, JsonResponse
from rest_framework import generics
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts import audit
from apps.accounts.permissions import IsAdminRole

from .models import HomeSlide, SiteConfig
from .responses import ok

logger = logging.getLogger("ku.app")


def _check_database() -> str:
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return "ok"
    except Exception:  # noqa: BLE001 - never leak details to the client
        logger.exception("Health check: database unavailable")
        return "error"


def _check_cache() -> str:
    try:
        cache.set("health-check", "1", timeout=5)
        return "ok" if cache.get("health-check") == "1" else "error"
    except Exception:  # noqa: BLE001
        logger.exception("Health check: cache unavailable")
        return "error"


class HealthView(APIView):
    """Liveness and dependency check used by the hosting platform and frontend."""

    authentication_classes: list = []
    permission_classes = [AllowAny]
    throttle_classes: list = []

    def get(self, request):
        checks = {"database": _check_database(), "cache": _check_cache()}
        healthy = all(value == "ok" for value in checks.values())
        payload = {
            "status": "ok" if healthy else "degraded",
            "version": settings.APP_VERSION,
            **checks,
        }
        return Response(payload, status=200 if healthy else 503)


def _wants_json(request) -> bool:
    return request.path.startswith("/api/")


def not_found(request, exception=None):
    if _wants_json(request):
        return JsonResponse(
            {
                "success": False,
                "data": None,
                "message": "The requested resource was not found",
                "errors": [],
            },
            status=404,
        )
    return serve_frontend(request)


def server_error(request):
    if _wants_json(request):
        return JsonResponse(
            {
                "success": False,
                "data": None,
                "message": "Something went wrong on our side. Please try again.",
                "errors": [],
            },
            status=500,
        )
    return JsonResponse({"success": False, "message": "Internal server error"}, status=500)


def serve_frontend(request, path=""):
    """Serves compiled React/Vite frontend assets (frontend/dist) and SPA routes."""
    from django.views.static import serve

    fe_root = (settings.BASE_DIR / "frontend").resolve()
    fe_dist = (fe_root / "dist").resolve()
    fe_public = (fe_root / "public").resolve()
    clean_path = path.strip("/")

    if clean_path:
        for base_dir in (fe_dist, fe_public):
            if not base_dir.exists():
                continue
            target = (base_dir / clean_path).resolve()
            if not target.is_relative_to(base_dir):
                return HttpResponseNotFound("Not found")
            if target.exists() and target.is_file():
                return serve(request, clean_path, document_root=base_dir)
        if clean_path.startswith(("assets/", "images/")):
            return HttpResponseNotFound("Asset not found")

    react_entry = fe_dist / "index.html"
    if react_entry.exists():
        return serve(request, "index.html", document_root=fe_dist)
    return serve(request, "index.html", document_root=fe_root)


def _serialize_slide(slide: HomeSlide) -> dict:
    return {
        "id": slide.id,
        "order": slide.order,
        "title": slide.title,
        "caption": slide.caption,
        "url": slide.image.url if slide.image else slide.image_url,
        "is_active": slide.is_active,
        "created_at": slide.created_at,
    }


def _site_appearance_payload() -> dict:
    cfg = SiteConfig.load()
    slides = list(HomeSlide.objects.filter(is_active=True).order_by("order", "id")[:6])
    return {
        "hero_slideshow_enabled": cfg.hero_slideshow_enabled,
        "hero_slide_interval_ms": cfg.hero_slide_interval_ms,
        "message_retention_days": cfg.message_retention_days,
        "slides": [_serialize_slide(s) for s in slides if s.image or s.image_url],
    }


class SiteAppearanceView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsAdminRole()]

    def get(self, request):
        return ok(_site_appearance_payload())

    def patch(self, request):
        cfg = SiteConfig.load()
        if "hero_slideshow_enabled" in request.data:
            cfg.hero_slideshow_enabled = bool(request.data["hero_slideshow_enabled"])
        if "hero_slide_interval_ms" in request.data:
            try:
                cfg.hero_slide_interval_ms = max(2000, min(20000, int(request.data["hero_slide_interval_ms"])))
            except (TypeError, ValueError):
                pass
        cfg.updated_by = request.user
        cfg.save()
        audit.record("admin.site_appearance_updated", actor=request.user, new={"hero_slideshow_enabled": cfg.hero_slideshow_enabled}, request=request)
        return ok(_site_appearance_payload(), "Home page appearance updated")


class HomeSlideManageView(APIView):
    permission_classes = [IsAdminRole]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request):
        if HomeSlide.objects.filter(is_active=True).count() >= 6:
            return Response({"success": False, "message": "Maximum of 6 active Home Page slides reached. Delete one before adding another."}, status=400)
        file_obj = request.FILES.get("image")
        image_url = (request.data.get("image_url") or "").strip()
        if not file_obj and not image_url:
            return Response({"success": False, "message": "Upload an image file or provide an image URL."}, status=400)
        if file_obj and file_obj.size > 6 * 1024 * 1024:
            return Response({"success": False, "message": "Slide image must be 6 MB or smaller."}, status=400)
        try:
            order = max(1, min(6, int(request.data.get("order") or (HomeSlide.objects.filter(is_active=True).count() + 1))))
        except (TypeError, ValueError):
            order = 1
        slide = HomeSlide.objects.create(
            order=order,
            title=(request.data.get("title") or "").strip()[:120],
            caption=(request.data.get("caption") or "").strip()[:220],
            image=file_obj,
            image_url=image_url,
            uploaded_by=request.user,
            is_active=True,
        )
        audit.record("admin.home_slide_added", actor=request.user, obj=slide, request=request)
        return ok(_site_appearance_payload(), "Home slide added", status=201)

    def delete(self, request, pk):
        slide = generics.get_object_or_404(HomeSlide, pk=pk)
        if slide.image:
            slide.image.delete(save=False)
        slide.delete()
        audit.record("admin.home_slide_deleted", actor=request.user, previous={"id": pk}, request=request)
        return ok(_site_appearance_payload(), "Home slide removed")


class RetentionPolicyView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        cfg = SiteConfig.load()
        return ok({"message_retention_days": cfg.message_retention_days, "updated_at": cfg.updated_at})

    def patch(self, request):
        cfg = SiteConfig.load()
        try:
            days = max(7, min(3650, int(request.data.get("message_retention_days") or 365)))
        except (TypeError, ValueError):
            return Response({"success": False, "message": "Invalid retention days."}, status=400)
        prev = cfg.message_retention_days
        cfg.message_retention_days = days
        cfg.updated_by = request.user
        cfg.save()
        audit.record("admin.retention_policy_updated", actor=request.user, previous={"days": prev}, new={"days": days}, request=request)
        return ok({"message_retention_days": cfg.message_retention_days, "updated_at": cfg.updated_at}, "Message retention policy saved")


class SuperAdminEscalationsView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        from apps.chatbot.models import AIResponseFlag
        from apps.messaging.models import MessageReport
        from apps.quizzes.models import QuizAttempt

        ai_flags = [
            {
                "kind": "ai_flag",
                "id": f.id,
                "category": f.category,
                "reporter": f.reporter.username,
                "summary": f.message.content[:140],
                "moderator_notes": f.moderator_notes,
                "created_at": f.created_at,
            }
            for f in AIResponseFlag.objects.select_related("reporter", "message").filter(status="ESCALATED")[:30]
        ]
        proctor = [
            {
                "kind": "proctoring",
                "id": a.id,
                "category": "QUIZ_CHEATING",
                "reporter": a.user.username,
                "summary": f"{a.quiz.course_code}: {a.tab_switches} tab switches, {a.duration_seconds}s",
                "moderator_notes": a.proctor_notes,
                "created_at": a.completed_at,
            }
            for a in QuizAttempt.objects.select_related("user", "quiz").filter(proctor_status="ESCALATED")[:30]
        ]
        msg_reports = [
            {
                "kind": "message_report",
                "id": r.id,
                "category": r.reason,
                "reporter": r.reporter.username,
                "summary": (r.message.body or r.details)[:140],
                "moderator_notes": r.moderator_notes,
                "created_at": r.created_at,
            }
            for r in MessageReport.objects.select_related("reporter", "message").filter(status="ESCALATED")[:30]
        ]
        return ok({"ai_flags": ai_flags, "proctoring": proctor, "message_reports": msg_reports})

    def patch(self, request):
        from apps.chatbot.models import AIResponseFlag
        from apps.messaging.models import MessageReport
        from apps.quizzes.models import QuizAttempt

        kind = (request.data.get("kind") or "").strip()
        item_id = request.data.get("id")
        resolution = (request.data.get("resolution") or "RESOLVED").strip().upper()
        if kind == "ai_flag":
            obj = generics.get_object_or_404(AIResponseFlag, pk=item_id)
            obj.status = "CONFIRMED" if resolution == "CONFIRMED" else "DISMISSED"
            obj.reviewed_by = request.user
            obj.save(update_fields=["status", "reviewed_by", "updated_at"])
        elif kind == "proctoring":
            obj = generics.get_object_or_404(QuizAttempt, pk=item_id)
            obj.proctor_status = "FLAGGED" if resolution == "CONFIRMED" else "CLEARED"
            obj.reviewed_by = request.user
            obj.save(update_fields=["proctor_status", "reviewed_by"])
        elif kind == "message_report":
            obj = generics.get_object_or_404(MessageReport, pk=item_id)
            obj.status = "RESOLVED" if resolution == "CONFIRMED" else "DISMISSED"
            obj.reviewed_by = request.user
            obj.save(update_fields=["status", "reviewed_by", "updated_at"])
        else:
            return Response({"success": False, "message": "Unknown escalation kind."}, status=400)
        audit.record("admin.escalation_resolved", actor=request.user, new={"kind": kind, "id": item_id, "resolution": resolution}, request=request)
        return ok({"ok": True}, "Escalation resolved")
