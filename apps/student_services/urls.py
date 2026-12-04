from django.urls import path

from .views import (
    AcademicCalendarListView,
    AcademicStandingView,
    CourseAIExplainView,
    CourseAIQuizView,
    JourneyMilestoneDetailView,
    JourneyMilestoneListView,
    MyKUDashboardView,
    StaffDirectoryListView,
)

app_name = "student_services"

urlpatterns = [
    path("dashboard/", MyKUDashboardView.as_view(), name="dashboard"),
    path("milestones/", JourneyMilestoneListView.as_view(), name="milestones-list"),
    path("milestones/<int:pk>/", JourneyMilestoneDetailView.as_view(), name="milestone-detail"),
    path("standing/", AcademicStandingView.as_view(), name="standing"),
    path("calendar/", AcademicCalendarListView.as_view(), name="calendar-list"),
    path("directory/", StaffDirectoryListView.as_view(), name="directory-list"),
    path("course-ai/explain/", CourseAIExplainView.as_view(), name="course-ai-explain"),
    path("course-ai/quiz/", CourseAIQuizView.as_view(), name="course-ai-quiz"),
]
