from django.urls import path

from .home_views import DiscoverFeedView, HomeFeedView
from .views import (
    HealthView,
    HomeSlideManageView,
    RetentionPolicyView,
    SiteAppearanceView,
    SuperAdminEscalationsView,
)

app_name = "core"

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("home/", HomeFeedView.as_view(), name="home-feed"),
    path("discover/", DiscoverFeedView.as_view(), name="discover-feed"),
    path("site-appearance/", SiteAppearanceView.as_view(), name="site-appearance"),
    path("site-appearance/slides/", HomeSlideManageView.as_view(), name="site-slide-create"),
    path("site-appearance/slides/<int:pk>/", HomeSlideManageView.as_view(), name="site-slide-delete"),
    path("admin/retention-policy/", RetentionPolicyView.as_view(), name="admin-retention-policy"),
    path("admin/escalations/", SuperAdminEscalationsView.as_view(), name="admin-escalations"),
]
