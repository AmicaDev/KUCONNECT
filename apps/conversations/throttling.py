from rest_framework.throttling import SimpleRateThrottle


class ChatActorThrottle(SimpleRateThrottle):
    """Per signed-in user, or per guest session (falling back to IP)."""

    scope = "chat"

    def get_cache_key(self, request, view):
        user = request.user
        if user and user.is_authenticated:
            ident = f"u{user.pk}"
        else:
            ident = f"g{request.session.get('guest_id') or self.get_ident(request)}"
        return self.cache_format % {"scope": self.scope, "ident": ident}


class ChatIPThrottle(SimpleRateThrottle):
    """Loose cap per IP address. Campus networks share addresses, so this is generous."""

    scope = "chat_ip"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}
