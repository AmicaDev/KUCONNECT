from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path

from apps.core.views import serve_frontend

handler404 = "apps.core.views.not_found"
handler500 = "apps.core.views.server_error"

urlpatterns = [
    path(settings.DJANGO_ADMIN_URL, admin.site.urls),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/knowledge/", include("apps.knowledge_base.urls")),
    path("api/v1/chat/", include("apps.conversations.urls")),
    path("api/v1/feedback/", include("apps.conversations.feedback_urls")),
    path("api/v1/support/", include("apps.support.urls")),
    path("api/v1/chatbot/", include("apps.chatbot.urls")),
    path("api/v1/analytics/", include("apps.analytics.urls")),
    path("api/v1/notifications/", include("apps.notifications.urls")),
    path("api/v1/student/", include("apps.student_services.urls")),
    path("api/v1/programmes/", include("apps.programmes.urls")),
    path("api/v1/messages/", include("apps.messaging.urls")),
    path("api/v1/groups/", include("apps.groups.urls")),
    path("api/v1/quizzes/", include("apps.quizzes.urls")),
    path("api/v1/", include("apps.core.urls")),
]

urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

urlpatterns += [
    re_path(r"^(?P<path>.*)$", serve_frontend, name="frontend"),
]
