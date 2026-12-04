from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

app_name = "support"

router = DefaultRouter()
router.register("tickets", views.TicketViewSet, basename="ticket")

urlpatterns = [
    path("departments/", views.DepartmentListView.as_view(), name="departments"),
    path("", include(router.urls)),
]
