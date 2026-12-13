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
from apps.accounts.permissions import IsAdminRole, IsDeveloper

from .models import HomeSlide, SiteConfig, SystemFeedback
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


def _attach_frontend_cache_headers(resp, rel_path: str):
    norm = (rel_path or "").strip("/").lower()
    if norm in ("", "index.html", "sw.js", "manifest.json"):
        resp["Cache-Control"] = "no-cache, no-store, must-revalidate"
    elif norm.startswith("assets/"):
        resp["Cache-Control"] = "public, max-age=31536000, immutable"
    elif norm.startswith("images/"):
        resp["Cache-Control"] = "public, max-age=86400"
    return resp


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
                return _attach_frontend_cache_headers(serve(request, clean_path, document_root=base_dir), clean_path)
        if clean_path.startswith(("assets/", "images/")):
            return HttpResponseNotFound("Asset not found")

    react_entry = fe_dist / "index.html"
    if react_entry.exists():
        return _attach_frontend_cache_headers(serve(request, "index.html", document_root=fe_dist), "index.html")
    return _attach_frontend_cache_headers(serve(request, "index.html", document_root=fe_root), "index.html")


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


SITE_APPEARANCE_CACHE_KEY = "ku:site_appearance:v1"


def _default_site_appearance_payload() -> dict:
    return {
        "hero_slideshow_enabled": False,
        "hero_slide_interval_ms": 5000,
        "message_retention_days": 365,
        "marquee_text": "",
        "marquee_active": False,
        "slides": [],
    }


def _invalidate_site_appearance_cache() -> None:
    try:
        cache.delete(SITE_APPEARANCE_CACHE_KEY)
    except Exception:  # noqa: BLE001
        pass


def _site_appearance_payload() -> dict:
    try:
        cached = cache.get(SITE_APPEARANCE_CACHE_KEY)
        if isinstance(cached, dict):
            return cached
    except Exception:  # noqa: BLE001
        pass

    try:
        cfg = SiteConfig.load()
        slides = list(HomeSlide.objects.filter(is_active=True).order_by("order", "id")[:6])
        payload = {
            "hero_slideshow_enabled": cfg.hero_slideshow_enabled,
            "hero_slide_interval_ms": cfg.hero_slide_interval_ms,
            "message_retention_days": cfg.message_retention_days,
            "marquee_text": cfg.marquee_text or "",
            "marquee_active": bool(cfg.marquee_active and (cfg.marquee_text or "").strip()),
            "slides": [_serialize_slide(s) for s in slides if s.image or s.image_url],
        }
        try:
            cache.set(SITE_APPEARANCE_CACHE_KEY, payload, timeout=60)
        except Exception:  # noqa: BLE001
            pass
        return payload
    except Exception:  # noqa: BLE001
        logger.exception("Could not load site appearance; returning safe defaults")
        return _default_site_appearance_payload()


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
        _invalidate_site_appearance_cache()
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
        _invalidate_site_appearance_cache()
        return ok(_site_appearance_payload(), "Home slide added", status=201)

    def delete(self, request, pk):
        slide = generics.get_object_or_404(HomeSlide, pk=pk)
        if slide.image:
            slide.image.delete(save=False)
        slide.delete()
        _invalidate_site_appearance_cache()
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


def _serialize_feedback(fb: SystemFeedback) -> dict:
    return {
        "id": fb.id,
        "username": fb.user.username if fb.user else "anonymous",
        "display_name": fb.user.display_name if fb.user else "Anonymous",
        "category": fb.category,
        "message": fb.message,
        "status": fb.status,
        "developer_notes": fb.developer_notes,
        "created_at": fb.created_at,
        "updated_at": fb.updated_at,
    }


class UserSystemFeedbackView(APIView):
    """Any signed-in user can submit Review & Feedback (<= 200 words) forwarded to the Developer."""

    from rest_framework.permissions import IsAuthenticated

    permission_classes = [IsAuthenticated]

    def post(self, request):
        category = (request.data.get("category") or SystemFeedback.Category.TECHNICAL).strip().upper()
        if category not in SystemFeedback.Category.values:
            category = SystemFeedback.Category.TECHNICAL
        message = (request.data.get("message") or "").strip()
        if not message:
            return Response({"success": False, "message": "Please write your feedback before submitting."}, status=400)
        word_count = len(message.split())
        if word_count > 200:
            return Response(
                {"success": False, "message": f"Feedback must not exceed 200 words (currently {word_count} words)."},
                status=400,
            )
        fb = SystemFeedback.objects.create(user=request.user, category=category, message=message)
        return ok(
            _serialize_feedback(fb),
            "Thank you! Your feedback has been forwarded to the Developer to help improve system performance.",
            status=201,
        )


class DeveloperOverviewView(APIView):
    """Developer Console telemetry: system performance, API latency, DB/cache health, user stats, feedbacks."""

    permission_classes = [IsDeveloper]

    def get(self, request):
        from django.contrib.auth import get_user_model
        from django.db.models import Avg, Count
        from apps.chatbot.models import AIProviderLog
        from apps.conversations.models import ChatMessage
        from apps.messaging.models import DirectMessage, MessageThread

        User = get_user_model()
        cfg = SiteConfig.load()
        logs_agg = AIProviderLog.objects.aggregate(
            total_calls=Count("id"),
            avg_latency_ms=Avg("latency_ms"),
        )
        failed_calls = AIProviderLog.objects.filter(ok=False).count()
        role_counts = {
            row["role"]: row["c"]
            for row in User.objects.values("role").annotate(c=Count("id"))
        }
        return ok(
            {
                "health": {"database": _check_database(), "cache": _check_cache(), "version": settings.APP_VERSION},
                "api_performance": {
                    "total_ai_calls": logs_agg["total_calls"] or 0,
                    "failed_ai_calls": failed_calls,
                    "avg_latency_ms": round(logs_agg["avg_latency_ms"] or 0.0, 1),
                },
                "totals": {
                    "users": User.objects.count(),
                    "active_users": User.objects.filter(is_active=True).count(),
                    "role_counts": role_counts,
                    "direct_messages": DirectMessage.objects.count(),
                    "message_threads": MessageThread.objects.count(),
                    "ai_messages": ChatMessage.objects.count(),
                    "open_feedbacks": SystemFeedback.objects.exclude(status=SystemFeedback.Status.RESOLVED).count(),
                },
                "marquee": {"text": cfg.marquee_text or "", "active": bool(cfg.marquee_active)},
            }
        )


class DeveloperFeedbackManageView(APIView):
    permission_classes = [IsDeveloper]

    def get(self, request):
        qs = SystemFeedback.objects.select_related("user").all()[:100]
        return ok([_serialize_feedback(f) for f in qs])

    def patch(self, request, pk):
        fb = generics.get_object_or_404(SystemFeedback, pk=pk)
        st = (request.data.get("status") or "").strip().upper()
        if st in SystemFeedback.Status.values:
            fb.status = st
        if "developer_notes" in request.data:
            fb.developer_notes = str(request.data.get("developer_notes") or "").strip()[:1000]
        fb.save()
        return ok(_serialize_feedback(fb), "Feedback updated")


class DeveloperAdminManageView(APIView):
    """Developer creates and manages Administrators and Knowledge Base Admins."""

    permission_classes = [IsDeveloper]

    def get(self, request):
        from django.contrib.auth import get_user_model

        User = get_user_model()
        admins = User.objects.filter(role__in=["ADMIN", "KNOWLEDGE_ADMIN", "MODERATOR", "DEVELOPER"]).order_by("-created_at")[:60]
        return ok(
            [
                {
                    "id": u.id,
                    "username": u.username,
                    "email": u.email,
                    "display_name": u.display_name,
                    "role": u.role,
                    "is_active": u.is_active,
                    "created_at": u.created_at,
                }
                for u in admins
            ]
        )

    def post(self, request):
        from django.contrib.auth import get_user_model
        from apps.accounts.models import StudentProfile

        User = get_user_model()
        username = (request.data.get("username") or "").strip()
        email = (request.data.get("email") or "").strip().lower()
        password = request.data.get("password") or ""
        first_name = (request.data.get("first_name") or "").strip()[:60]
        last_name = (request.data.get("last_name") or "").strip()[:60]
        role = (request.data.get("role") or "KNOWLEDGE_ADMIN").strip().upper()
        if role not in ("ADMIN", "KNOWLEDGE_ADMIN", "MODERATOR"):
            return Response({"success": False, "message": "Role must be ADMIN, KNOWLEDGE_ADMIN, or MODERATOR."}, status=400)
        if not username or not email or len(password) < 8:
            return Response({"success": False, "message": "Username, email, and password (8+ chars) are required."}, status=400)
        if User.objects.filter(username__iexact=username).exists() or User.objects.filter(email__iexact=email).exists():
            return Response({"success": False, "message": "Username or email already exists."}, status=400)

        u = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name,
            role=role,
            email_verified=True,
            is_staff=True,
        )
        StudentProfile.objects.get_or_create(user=u, defaults={"university": "Kampala University", "onboarding_completed": True})
        audit.record("developer.admin_created", actor=request.user, obj=u, new={"username": username, "role": role}, request=request)
        return ok({"id": u.id, "username": u.username, "email": u.email, "role": u.role, "is_active": u.is_active}, f"Created {role} account @{u.username}", status=201)

    def patch(self, request, pk):
        from django.contrib.auth import get_user_model

        User = get_user_model()
        u = generics.get_object_or_404(User, pk=pk)
        if u.role == "SUPERADMIN" and request.user.role != "SUPERADMIN":
            return Response({"success": False, "message": "Cannot modify Super Admin."}, status=403)
        if "is_active" in request.data:
            u.is_active = bool(request.data["is_active"])
        if "role" in request.data:
            new_role = str(request.data["role"]).strip().upper()
            if new_role in ("ADMIN", "KNOWLEDGE_ADMIN", "MODERATOR", "STUDENT"):
                u.role = new_role
                u.is_staff = new_role in ("ADMIN", "KNOWLEDGE_ADMIN", "MODERATOR")
        u.save()
        return ok({"id": u.id, "username": u.username, "role": u.role, "is_active": u.is_active}, "Admin account updated")


class DeveloperClearCacheView(APIView):
    """Safely clears application cache without affecting PostgreSQL database records."""

    permission_classes = [IsDeveloper]

    def post(self, request):
        cache.clear()
        audit.record("developer.cache_cleared", actor=request.user, request=request)
        return ok({"cache_cleared": True, "database": _check_database()}, "Application cache cleared safely without affecting database")


class DeveloperMarqueeView(APIView):
    """Set or toggle the top running marquee announcement (strictly <= 30 words)."""

    permission_classes = [IsDeveloper]

    def patch(self, request):
        cfg = SiteConfig.load()
        if "marquee_text" in request.data:
            txt = (request.data.get("marquee_text") or "").strip()
            words = txt.split()
            if len(words) > 30:
                return Response(
                    {"success": False, "message": f"Marquee text must not exceed 30 words (currently {len(words)} words)."},
                    status=400,
                )
            cfg.marquee_text = txt
        if "marquee_active" in request.data:
            cfg.marquee_active = bool(request.data["marquee_active"])
        cfg.updated_by = request.user
        cfg.save()
        _invalidate_site_appearance_cache()
        audit.record("developer.marquee_updated", actor=request.user, new={"active": cfg.marquee_active, "text": cfg.marquee_text}, request=request)
        return ok({"marquee_text": cfg.marquee_text, "marquee_active": cfg.marquee_active}, "Top marquee banner updated")


class DeveloperRecycleContainerView(APIView):
    """Recycle Container holding deleted chats, messages, images, and videos; auto-erases items > 30 days old."""

    permission_classes = [IsDeveloper]

    def _auto_purge_30_days(self) -> int:
        from datetime import timedelta
        from django.utils import timezone
        from apps.conversations.models import ChatSession
        from apps.messaging.models import DirectMessage, MessageThread

        cutoff = timezone.now() - timedelta(days=30)
        purged = 0
        old_msgs = DirectMessage.objects.filter(deleted_for_everyone=True, created_at__lt=cutoff)
        purged += old_msgs.count()
        old_msgs.delete()
        old_threads = MessageThread.objects.filter(is_deleted=True, deleted_at__lt=cutoff)
        purged += old_threads.count()
        old_threads.delete()
        old_sessions = ChatSession.objects.filter(is_deleted=True, deleted_at__lt=cutoff)
        purged += old_sessions.count()
        old_sessions.delete()
        return purged

    def get(self, request):
        from apps.conversations.models import ChatSession
        from apps.messaging.models import DirectMessage, MessageThread

        auto_purged = self._auto_purge_30_days()
        items = []
        for m in DirectMessage.objects.filter(deleted_for_everyone=True).select_related("sender", "thread").order_by("-created_at")[:50]:
            items.append(
                {
                    "kind": "message",
                    "id": m.id,
                    "media_type": m.message_type,
                    "owner": m.sender.username if m.sender else "unknown",
                    "title": m.attachment_name or f"Deleted {m.message_type} in Thread #{m.thread_id}",
                    "deleted_at": m.created_at,
                }
            )
        for t in MessageThread.objects.filter(is_deleted=True).order_by("-deleted_at")[:50]:
            items.append(
                {
                    "kind": "thread",
                    "id": t.id,
                    "media_type": t.thread_type,
                    "owner": t.deleted_by.username if t.deleted_by else "user",
                    "title": t.title or f"Chat Thread #{t.id}",
                    "deleted_at": t.deleted_at or t.created_at,
                }
            )
        for s in ChatSession.objects.filter(is_deleted=True).order_by("-deleted_at")[:50]:
            items.append(
                {
                    "kind": "ai_session",
                    "id": s.id,
                    "media_type": "AI_CHAT",
                    "owner": s.user.username if s.user else "guest",
                    "title": s.title or f"AI Session #{s.id}",
                    "deleted_at": s.deleted_at or s.updated_at,
                }
            )
        return ok({"items": items, "auto_purged_30d": auto_purged, "retention_days": 30})

    def delete(self, request, kind, item_id):
        from apps.conversations.models import ChatSession
        from apps.messaging.models import DirectMessage, MessageThread

        if kind == "message":
            obj = generics.get_object_or_404(DirectMessage, pk=item_id)
            if obj.attachment:
                obj.attachment.delete(save=False)
            obj.delete()
        elif kind == "thread":
            obj = generics.get_object_or_404(MessageThread, pk=item_id)
            obj.delete()
        elif kind == "ai_session":
            obj = generics.get_object_or_404(ChatSession, pk=item_id)
            obj.delete()
        else:
            return Response({"success": False, "message": "Invalid recycle item kind."}, status=400)
        audit.record("developer.recycle_purged", actor=request.user, previous={"kind": kind, "id": item_id}, request=request)
        return ok({"purged": True, "kind": kind, "id": item_id}, "Item permanently erased from Recycle Container")
