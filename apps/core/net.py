import ipaddress

from django.conf import settings


def client_ip(request) -> str | None:
    """Best-effort client IP. Honours X-Forwarded-For only when NUM_PROXIES is set.

    NUM_PROXIES is the number of trusted proxies in front of Django. With 0 (default) the
    header is ignored, because clients can forge it.
    """
    meta = request.META
    candidate = meta.get("REMOTE_ADDR", "")
    proxies = getattr(settings, "NUM_PROXIES", 0)
    forwarded = meta.get("HTTP_X_FORWARDED_FOR", "")
    if proxies and forwarded:
        addrs = [a.strip() for a in forwarded.split(",") if a.strip()]
        if addrs:
            candidate = addrs[-min(proxies, len(addrs))]
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return None
