"""URLConf used only by tests to exercise the error envelope end to end."""
from django.urls import include, path
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView


class NeedsAuthView(APIView):
    def get(self, request):
        return Response({"secret": True})


class InvalidView(APIView):
    authentication_classes: list = []
    permission_classes: list = []

    def post(self, request):
        raise ValidationError({"message": ["Message cannot be empty"]})


class BoomView(APIView):
    authentication_classes: list = []
    permission_classes: list = []

    def get(self, request):
        raise RuntimeError("database password=hunter2 exploded")


urlpatterns = [
    path("api/v1/", include("apps.core.urls")),
    path("api/v1/protected/", NeedsAuthView.as_view()),
    path("api/v1/invalid/", InvalidView.as_view()),
    path("api/v1/boom/", BoomView.as_view()),
]
