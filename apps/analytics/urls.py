from django.urls import path

from . import views

app_name = "analytics"

urlpatterns = [
    path("overview/", views.OverviewView.as_view(), name="overview"),
    path("questions/", views.QuestionsView.as_view(), name="questions"),
    path("chats/", views.ChatsView.as_view(), name="chats"),
    path("ai-performance/", views.AIPerformanceView.as_view(), name="ai-performance"),
    path("knowledge-health/", views.KnowledgeHealthView.as_view(), name="knowledge-health"),
    path("tickets/", views.TicketSummaryView.as_view(), name="tickets"),
]
