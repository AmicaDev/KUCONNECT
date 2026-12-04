from django.urls import path

from . import views

app_name = "chatbot"

urlpatterns = [
    path("settings/", views.AISettingsView.as_view(), name="settings"),
    path("logs/", views.AIProviderLogListView.as_view(), name="logs"),
]
