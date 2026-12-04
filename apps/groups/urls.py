from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    GroupDetailView,
    GroupListView,
    GroupPostsView,
    JoinGroupView,
    LeaveGroupView,
    ModerationReportViewSet,
    ReportCreateView,
)

app_name = "groups"

router = DefaultRouter()
router.register("moderation/reports", ModerationReportViewSet, basename="moderation-report")

urlpatterns = [
    path("", GroupListView.as_view(), name="list"),
    path("<int:pk>/", GroupDetailView.as_view(), name="detail"),
    path("<int:pk>/join/", JoinGroupView.as_view(), name="join"),
    path("<int:pk>/leave/", LeaveGroupView.as_view(), name="leave"),
    path("<int:pk>/posts/", GroupPostsView.as_view(), name="posts"),
    path("report/", ReportCreateView.as_view(), name="report-create"),
    path("", include(router.urls)),
]
