from . import presence


class UserPresenceMiddleware:
    """Automatically tracks Online/Offline presence for authenticated API users without blocking static/SPA routes."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path.rstrip("/")
        if path.startswith("/api/") and path not in ("/api/v1/health", "/api/v1/auth/logout", "/api/v1/auth/presence"):
            try:
                user = getattr(request, "user", None)
                if user and getattr(user, "is_authenticated", False):
                    presence.mark_online(user)
            except Exception:  # noqa: BLE001 - never break page/API rendering if DB/cache is momentarily down
                pass
        return self.get_response(request)
