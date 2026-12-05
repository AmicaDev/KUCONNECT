from django.urls import path

from . import views

app_name = "chatbot"

urlpatterns = [
    path("settings/", views.AISettingsView.as_view(), name="settings"),
    path("logs/", views.AIProviderLogListView.as_view(), name="logs"),
    path("knowledge/ai-config/", views.KnowledgeAIConfigView.as_view(), name="knowledge-ai-config"),
    path("knowledge/telemetry/", views.KnowledgeTelemetryView.as_view(), name="knowledge-telemetry"),
    path("flags/", views.AIResponseFlagCreateView.as_view(), name="ai-flag-create"),
    path("moderation/flags/", views.ModeratorAIFlagView.as_view(), name="mod-ai-flags"),
    path("moderation/flags/<int:pk>/", views.ModeratorAIFlagView.as_view(), name="mod-ai-flag-detail"),
]
