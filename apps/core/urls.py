from django.urls import path

from .home_views import DiscoverFeedView, HomeFeedView
from .views import (
    DeveloperAdminManageView,
    DeveloperClearCacheView,
    DeveloperFeedbackManageView,
    DeveloperMarqueeView,
    DeveloperOverviewView,
    DeveloperRecycleContainerView,
    HealthView,
    HomeSlideManageView,
    RetentionPolicyView,
    SiteAppearanceView,
    SuperAdminEscalationsView,
    UserSystemFeedbackView,
)

app_name = "core"

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("home/", HomeFeedView.as_view(), name="home-feed"),
    path("discover/", DiscoverFeedView.as_view(), name="discover-feed"),
    path("site-appearance/", SiteAppearanceView.as_view(), name="site-appearance"),
    path("site-appearance/slides/", HomeSlideManageView.as_view(), name="site-slide-create"),
    path("site-appearance/slides/<int:pk>/", HomeSlideManageView.as_view(), name="site-slide-delete"),
    path("feedback-review/", UserSystemFeedbackView.as_view(), name="user-system-feedback"),
    path("developer/overview/", DeveloperOverviewView.as_view(), name="developer-overview"),
    path("developer/feedbacks/", DeveloperFeedbackManageView.as_view(), name="developer-feedbacks"),
    path("developer/feedbacks/<int:pk>/", DeveloperFeedbackManageView.as_view(), name="developer-feedback-detail"),
    path("developer/admins/", DeveloperAdminManageView.as_view(), name="developer-admins"),
    path("developer/admins/<int:pk>/", DeveloperAdminManageView.as_view(), name="developer-admin-detail"),
    path("developer/clear-cache/", DeveloperClearCacheView.as_view(), name="developer-clear-cache"),
    path("developer/marquee/", DeveloperMarqueeView.as_view(), name="developer-marquee"),
    path("developer/recycle-container/", DeveloperRecycleContainerView.as_view(), name="developer-recycle-list"),
    path("developer/recycle-container/<str:kind>/<int:item_id>/", DeveloperRecycleContainerView.as_view(), name="developer-recycle-purge"),
    path("admin/retention-policy/", RetentionPolicyView.as_view(), name="admin-retention-policy"),
    path("admin/escalations/", SuperAdminEscalationsView.as_view(), name="admin-escalations"),
]
