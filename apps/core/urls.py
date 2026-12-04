from django.urls import path

from .home_views import DiscoverFeedView, HomeFeedView
from .views import HealthView

app_name = "core"

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("home/", HomeFeedView.as_view(), name="home-feed"),
    path("discover/", DiscoverFeedView.as_view(), name="discover-feed"),
]
