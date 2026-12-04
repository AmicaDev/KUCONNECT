"""ASGI entry point supporting HTTP and Django Channels WebSocket routing."""
import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")
django_asgi_app = get_asgi_application()

try:
    from channels.auth import AuthMiddlewareStack
    from channels.routing import ProtocolTypeRouter, URLRouter
    import apps.messaging.routing

    application = ProtocolTypeRouter(
        {
            "http": django_asgi_app,
            "websocket": AuthMiddlewareStack(
                URLRouter(apps.messaging.routing.websocket_urlpatterns)
            ),
        }
    )
except ImportError:
    application = django_asgi_app
