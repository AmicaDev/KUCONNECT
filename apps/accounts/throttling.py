from rest_framework.throttling import SimpleRateThrottle, UserRateThrottle

from . import roles


class RoleAwareUserRateThrottle(UserRateThrottle):
    """Per-user throttle with a higher 'admin' tier for administrator roles."""

    def allow_request(self, request, view):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            self.scope = "admin" if getattr(user, "role", None) in roles.ADMIN_ROLES else "user"
            self.rate = self.get_rate()
            self.num_requests, self.duration = self.parse_rate(self.rate)
        return super().allow_request(request, view)


class AuthRateThrottle(SimpleRateThrottle):
    """Per-IP limit for login, registration, resend and password-reset endpoints."""

    scope = "auth"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class PollRateThrottle(SimpleRateThrottle):
    """Generous rate limit for lightweight chat polling, presence, and status feed reads."""

    scope = "poll"

    def get_cache_key(self, request, view):
        user = getattr(request, "user", None)
        ident = f"u:{user.pk}" if user is not None and user.is_authenticated else self.get_ident(request)
        return self.cache_format % {"scope": self.scope, "ident": ident}
