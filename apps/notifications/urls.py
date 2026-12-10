from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

app_name = "notifications"

router = DefaultRouter()
router.register("announcements", views.AnnouncementViewSet, basename="announcement")

urlpatterns = [
    path("", views.NotificationListView.as_view(), name="list"),
    path("unread-count/", views.NotificationUnreadCountView.as_view(), name="unread-count"),
    path("<int:pk>/", views.NotificationDeleteView.as_view(), name="delete"),
    path("<int:pk>/read/", views.NotificationMarkReadView.as_view(), name="mark-read"),
    path("read-all/", views.NotificationMarkAllReadView.as_view(), name="read-all"),
    path("whats-new/", views.WhatsNewListView.as_view(), name="whats-new"),
    path("system-alerts/", views.SystemAlertsView.as_view(), name="system-alerts"),
    path("admin/send/", views.AdminSendNotificationView.as_view(), name="admin-send"),
    path("admin/sent/", views.AdminSentAlertsView.as_view(), name="admin-sent"),
    path("", include(router.urls)),
]
