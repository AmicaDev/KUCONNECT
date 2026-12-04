from . import presence


class UserPresenceMiddleware:
    """Automatically tracks Online/Offline presence for authenticated users."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user and getattr(user, "is_authenticated", False):
            path = request.path.rstrip("/")
            if path not in ("/api/v1/auth/logout", "/api/v1/auth/presence"):
                presence.mark_online(user)
        return self.get_response(request)
