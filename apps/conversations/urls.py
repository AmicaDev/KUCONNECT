from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

app_name = "chat"

router = DefaultRouter()
router.register("sessions", views.ChatSessionViewSet, basename="session")

urlpatterns = [
    path("message/", views.ChatMessageView.as_view(), name="message"),
    path("cgpa-simulate/", views.CGPASimulatorView.as_view(), name="cgpa-simulate"),
    path("admin/sessions/", views.AdminSessionListView.as_view(), name="admin-sessions-list"),
    path("admin/sessions/<uuid:public_id>/", views.AdminSessionDetailView.as_view(), name="admin-sessions-detail"),
    path("", include(router.urls)),
]
