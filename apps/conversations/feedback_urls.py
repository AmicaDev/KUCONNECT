from django.urls import path

from . import views

app_name = "feedback"

urlpatterns = [
    path("", views.FeedbackView.as_view(), name="submit"),
    path("review/", views.FeedbackReviewView.as_view(), name="review"),
]
