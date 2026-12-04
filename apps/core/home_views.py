from datetime import date
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from apps.core.responses import ok


class HomeFeedView(APIView):
    """Consolidated feed for the Social Home Dashboard."""

    permission_classes = [AllowAny]

    def get(self, request):
        user = request.user
        display_name = user.display_name if user.is_authenticated else "Kampala University Student"

        from apps.groups.models import StudyGroup
        from apps.groups.serializers import GroupListSerializer
        from apps.notifications.models import Announcement
        from apps.notifications.serializers import AnnouncementSerializer
        from apps.student_services.models import AcademicCalendarEvent
        from apps.student_services.serializers import AcademicCalendarEventSerializer

        announcements = Announcement.objects.filter(is_active=True).order_by("-priority", "-published_at")[:3]
        upcoming_events = AcademicCalendarEvent.objects.filter(start_date__gte=date.today()).order_by("start_date")[:4]
        featured_groups = StudyGroup.objects.filter(is_active=True).order_by("-created_at")[:3]

        return ok(
            {
                "greeting": f"Welcome back, {display_name}!",
                "announcements": AnnouncementSerializer(announcements, many=True).data,
                "upcoming_events": AcademicCalendarEventSerializer(upcoming_events, many=True).data,
                "featured_groups": GroupListSerializer(featured_groups, many=True, context={"request_user": user}).data,
            }
        )


class DiscoverFeedView(APIView):
    """Feed for the Campus Discovery Hub."""

    permission_classes = [AllowAny]

    def get(self, request):
        from apps.knowledge_base.models import FAQ, Category
        from apps.programmes.models import Programme
        from apps.programmes.serializers import ProgrammeListSerializer

        programmes = Programme.objects.filter(is_active=True)[:4]
        categories = Category.objects.filter(is_active=True).values("name", "slug")[:6]
        popular_faqs = FAQ.objects.filter(status="PUBLISHED").values("public_id", "question", "category__name")[:5]

        return ok(
            {
                "trending_programmes": ProgrammeListSerializer(programmes, many=True).data,
                "categories": list(categories),
                "popular_faqs": list(popular_faqs),
            }
        )
