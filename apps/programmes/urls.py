from django.urls import path

from .views import (
    EligibilityCheckView,
    FacultyListView,
    ProgrammeDetailByCodeView,
    ProgrammeDetailView,
    ProgrammeListView,
)

app_name = "programmes"

urlpatterns = [
    path("", ProgrammeListView.as_view(), name="list"),
    path("<int:pk>/", ProgrammeDetailView.as_view(), name="detail"),
    path("code/<str:code>/", ProgrammeDetailByCodeView.as_view(), name="detail-by-code"),
    path("faculties/", FacultyListView.as_view(), name="faculties-list"),
    path("check-eligibility/", EligibilityCheckView.as_view(), name="check-eligibility"),
]
