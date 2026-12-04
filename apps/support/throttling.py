from rest_framework.throttling import SimpleRateThrottle


class TicketActorThrottle(SimpleRateThrottle):
    """New tickets per signed-in user or guest session."""

    scope = "ticket"

    def get_cache_key(self, request, view):
        user = request.user
        ident = f"u{user.pk}" if user.is_authenticated else f"g{request.session.get('guest_id', '')}"
        return self.cache_format % {"scope": self.scope, "ident": ident}


class TicketIPThrottle(SimpleRateThrottle):
    scope = "ticket_ip"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}
