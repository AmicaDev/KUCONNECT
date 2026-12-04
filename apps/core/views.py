import logging

from django.conf import settings
from django.core.cache import cache
from django.db import connection
from django.http import HttpResponseNotFound, JsonResponse
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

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
