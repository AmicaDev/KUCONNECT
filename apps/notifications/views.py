from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone
from rest_framework import generics, viewsets
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts import audit, roles
from apps.accounts.permissions import IsAdminRole, IsStaffRole, role_required
from apps.core.responses import ok

User = get_user_model()

from .models import Announcement, Notification, WhatsNewRelease
from .serializers import (
    AnnouncementSerializer,
    NotificationSerializer,
    WhatsNewReleaseSerializer,
)


class NotificationListView(generics.ListAPIView):
    """Personal notifications for the authenticated student or staff member."""

    permission_classes = [IsAuthenticated]
    serializer_class = NotificationSerializer

    def get_queryset(self):
        qs = Notification.objects.filter(recipient=self.request.user)
        if self.request.query_params.get("unread") in ("1", "true"):
            qs = qs.filter(is_read=False)
        return qs


class NotificationUnreadCountView(APIView):
    """Fast unread badge count for the app top bar."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        count = Notification.objects.filter(recipient=request.user, is_read=False).count()
        return ok({"unread_count": count})


class NotificationMarkReadView(APIView):
    """Mark a specific notification as read."""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        try:
            notif = Notification.objects.get(pk=pk, recipient=request.user)
            if not notif.is_read:
                notif.is_read = True
                notif.read_at = timezone.now()
                notif.save(update_fields=["is_read", "read_at"])
            return ok(NotificationSerializer(notif).data, "Marked as read")
        except Notification.DoesNotExist:
            return Response({"success": False, "message": "Notification not found"}, status=404)


class NotificationMarkAllReadView(APIView):
    """Mark all notifications for the user as read."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        now = timezone.now()
        updated = Notification.objects.filter(recipient=request.user, is_read=False).update(
            is_read=True, read_at=now
        )
        return ok({"updated_count": updated}, f"Marked {updated} notifications as read")


class NotificationDeleteView(APIView):
    """Allow users to delete a notification after reading."""

    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        deleted, _ = Notification.objects.filter(pk=pk, recipient=request.user).delete()
        if not deleted:
            return Response({"success": False, "message": "Notification not found"}, status=404)
        return ok({"deleted_id": pk}, "Notification deleted")


class AnnouncementViewSet(viewsets.ModelViewSet):
    """Campus and institutional announcements."""

    serializer_class = AnnouncementSerializer

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsStaffRole()]
        return [AllowAny()]

    def get_queryset(self):
        now = timezone.now()
        qs = Announcement.objects.filter(is_active=True).filter(
            Q(expires_at__isnull=True) | Q(expires_at__gt=now)
        )
        user = self.request.user
        if not user.is_authenticated or user.role == "GUEST":
            qs = qs.filter(audience__in=[Announcement.Audience.ALL, Announcement.Audience.STUDENTS])
        elif user.role in ("STAFF", "ADMIN", "SUPERADMIN", "LECTURER"):
            pass  # Staff sees all audiences
        else:
            qs = qs.filter(audience__in=[Announcement.Audience.ALL, Announcement.Audience.STUDENTS])

        campus = self.request.query_params.get("campus")
        if campus:
            qs = qs.filter(campus__iexact=campus)
        return qs

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)


class WhatsNewListView(generics.ListAPIView):
    """Public feed of platform updates and feature releases."""

    permission_classes = [AllowAny]
    serializer_class = WhatsNewReleaseSerializer
    queryset = WhatsNewRelease.objects.all()


class SystemAlertsView(APIView):
    """Unread system upgrade, backup, and broadcast alerts for signed-in users."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        alerts = Notification.objects.filter(
            recipient=request.user,
            is_read=False,
            category__in=[
                Notification.Category.SYSTEM_UPGRADE,
                Notification.Category.SYSTEM_BACKUP,
                Notification.Category.ANNOUNCEMENT,
                Notification.Category.SYSTEM,
            ],
        ).order_by("-created_at")[:5]
        return ok(NotificationSerializer(alerts, many=True).data)


class AdminSendNotificationView(APIView):
    """Admin, Knowledge Admin, or Developer broadcast notifications & system alerts to users."""

    permission_classes = [role_required(roles.SUPERADMIN, roles.ADMIN, roles.KNOWLEDGE_ADMIN, roles.DEVELOPER)]

    def post(self, request):
        title = (request.data.get("title") or "").strip()[:150]
        message = (request.data.get("message") or "").strip()
        category = (request.data.get("category") or Notification.Category.SYSTEM).strip().upper()
        if category not in Notification.Category.values:
            category = Notification.Category.SYSTEM
        target = (request.data.get("target") or "all").strip().lower()
        department = (request.data.get("department") or "").strip()
        username = (request.data.get("username") or "").strip()
        link = (request.data.get("link") or "").strip()[:255]

        if not title or not message:
            return Response({"success": False, "message": "Title and message are required."}, status=400)

        recipients_qs = User.objects.filter(is_active=True).exclude(
            role__in=[User.Role.SUPERADMIN, User.Role.ADMIN]
        )
        if target == "students":
            recipients_qs = recipients_qs.filter(role=User.Role.STUDENT)
        elif target == "department" and department:
            recipients_qs = recipients_qs.filter(
                Q(student_profile__department__iexact=department)
                | Q(student_profile__programme__icontains=department)
            )
        elif target == "user" and username:
            recipients_qs = User.objects.filter(username__iexact=username, is_active=True)

        recipients = list(recipients_qs)
        notifs = [
            Notification(
                recipient=u,
                category=category,
                title=title,
                message=message,
                link=link,
            )
            for u in recipients
        ]
        if notifs:
            Notification.objects.bulk_create(notifs)

        if category in (
            Notification.Category.SYSTEM_UPGRADE,
            Notification.Category.SYSTEM_BACKUP,
            Notification.Category.ANNOUNCEMENT,
        ):
            Announcement.objects.create(
                title=title,
                body=message,
                audience=Announcement.Audience.STUDENTS if target == "students" else Announcement.Audience.ALL,
                priority=(
                    Announcement.Priority.URGENT
                    if category in (Notification.Category.SYSTEM_UPGRADE, Notification.Category.SYSTEM_BACKUP)
                    else Announcement.Priority.NORMAL
                ),
                author=request.user,
            )

        audit.record(
            "admin.notification_sent",
            actor=request.user,
            new={"title": title, "category": category, "target": target, "sent_count": len(notifs)},
            request=request,
        )
        try:
            from apps.messaging.views import publish_system_friend_post

            post_type = "SYSTEM_UPGRADE" if category == Notification.Category.SYSTEM_UPGRADE else "SYSTEM_UPDATE"
            publish_system_friend_post(request.user, post_type, title, message)
        except Exception:  # noqa: BLE001 - never fail notifications if status feed write fails
            pass
        return ok(
            {"sent_count": len(notifs), "category": category, "title": title},
            f"Notification sent to {len(notifs)} user(s)",
            status=201,
        )


class AdminSentAlertsView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        anns = Announcement.objects.select_related("author").order_by("-published_at")[:50]
        return ok(AnnouncementSerializer(anns, many=True).data)
