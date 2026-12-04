from django.urls import path

from .views import (
    AdminCourseUnitView,
    AdminCourseView,
    AdminDepartmentView,
    AdminGenerateDailyQuizzesView,
    AdminQuizActivityView,
    AdminQuizDetailView,
    AdminQuizListCreateView,
    DepartmentListView,
    GenerateDailyQuizView,
    QuizCampusLeaderboardView,
    QuizCatalogView,
    QuizDetailView,
    QuizListView,
    QuizMyAttemptsView,
    QuizSubmitView,
)

app_name = "quizzes"

urlpatterns = [
    path("", QuizListView.as_view(), name="list"),
    path("catalog/", QuizCatalogView.as_view(), name="catalog"),
    path("daily/generate/", GenerateDailyQuizView.as_view(), name="generate-daily"),
    path("departments/", DepartmentListView.as_view(), name="departments-list"),
    path("admin/departments/", AdminDepartmentView.as_view(), name="admin-departments"),
    path("admin/departments/<int:pk>/", AdminDepartmentView.as_view(), name="admin-department-detail"),
    path("admin/courses/", AdminCourseView.as_view(), name="admin-courses"),
    path("admin/courses/<int:pk>/", AdminCourseView.as_view(), name="admin-course-detail"),
    path("admin/units/", AdminCourseUnitView.as_view(), name="admin-units"),
    path("admin/units/<int:pk>/", AdminCourseUnitView.as_view(), name="admin-unit-detail"),
    path("admin/generate-daily/", AdminGenerateDailyQuizzesView.as_view(), name="admin-generate-daily"),
    path("admin/activity/", AdminQuizActivityView.as_view(), name="admin-activity"),
    path("admin/quizzes/", AdminQuizListCreateView.as_view(), name="admin-quizzes"),
    path("admin/quizzes/<int:pk>/", AdminQuizDetailView.as_view(), name="admin-quiz-detail"),
    path("my-attempts/", QuizMyAttemptsView.as_view(), name="my-attempts"),
    path("leaderboard/", QuizCampusLeaderboardView.as_view(), name="leaderboard"),
    path("<int:pk>/", QuizDetailView.as_view(), name="detail"),
    path("<int:pk>/submit/", QuizSubmitView.as_view(), name="submit"),
]
