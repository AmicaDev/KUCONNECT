from rest_framework.authentication import SessionAuthentication

_SAFE = ("GET", "HEAD", "OPTIONS", "TRACE")


class CsrfEnforcedSessionAuthentication(SessionAuthentication):
    """Session auth that enforces CSRF on every unsafe request, including anonymous ones.

    DRF's default only checks CSRF for logged-in users, which would leave login and
    registration open to cross-site forged requests.
    """

    def authenticate(self, request):
        result = super().authenticate(request)
        if result is None and request.method not in _SAFE:
            self.enforce_csrf(request)
        return result
