from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework import generics, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import internal_privileged_q, is_internal_privileged_user
from apps.accounts.permissions import IsStaffRole
from apps.core.responses import ok

from .models import GroupMembership, GroupPost, ModerationReport, StudyGroup
from .serializers import (
    CreateGroupSerializer,
    CreateReportSerializer,
    GroupDetailSerializer,
    GroupListSerializer,
    GroupPostSerializer,
    ModerationReportSerializer,
)

User = get_user_model()


class GroupListView(generics.ListCreateAPIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated()]
        return [AllowAny()]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return CreateGroupSerializer
        return GroupListSerializer

    def get_serializer_context(self):
        return {"request_user": self.request.user}

    def get_queryset(self):
        qs = StudyGroup.objects.filter(is_active=True).prefetch_related("memberships")
        q = self.request.query_params.get("q")
        if q:
            qs = qs.filter(Q(name__icontains=q) | Q(description__icontains=q) | Q(category__icontains=q))

        cat = self.request.query_params.get("category")
        if cat:
            qs = qs.filter(category__iexact=cat)

        if self.request.query_params.get("my_groups") in ("1", "true") and self.request.user.is_authenticated:
            qs = qs.filter(memberships__user=self.request.user)

        return qs

    def perform_create(self, serializer):
        group = serializer.save(creator=self.request.user)
        # Creator automatically becomes Group Administrator
        GroupMembership.objects.create(
            group=group,
            user=self.request.user,
            role=GroupMembership.Role.ADMIN,
        )


class GroupDetailView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    serializer_class = GroupDetailSerializer
    queryset = StudyGroup.objects.filter(is_active=True).prefetch_related("memberships__user")
    lookup_field = "pk"

    def get_serializer_context(self):
        return {"request_user": self.request.user}


class JoinGroupView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        group = generics.get_object_or_404(StudyGroup, pk=pk, is_active=True)

        if group.memberships.filter(user=request.user).exists():
            return ok({"joined": True}, "Already a member of this study group")

        current_count = group.memberships.count()
        if current_count >= group.max_members:
            return Response(
                {"success": False, "message": f"This group has reached its maximum capacity of {group.max_members} members."},
                status=400,
            )

        GroupMembership.objects.create(
            group=group,
            user=request.user,
            role=GroupMembership.Role.MEMBER,
        )
        return ok({"joined": True, "member_count": current_count + 1}, f"Successfully joined {group.name}", status=201)


class LeaveGroupView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        group = generics.get_object_or_404(StudyGroup, pk=pk)
        membership = group.memberships.filter(user=request.user).first()
        if membership:
            membership.delete()
        return ok({"left": True}, f"Left {group.name}")


class GroupPostsView(generics.ListCreateAPIView):
    serializer_class = GroupPostSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated()]
        return [AllowAny()]

    def get_queryset(self):
        group_id = self.kwargs["pk"]
        qs = GroupPost.objects.filter(group_id=group_id).select_related("author").order_by("created_at")
        if not is_internal_privileged_user(self.request.user):
            qs = qs.exclude(Q(is_ai_response=False) & internal_privileged_q("author__"))
        return qs

    def perform_create(self, serializer):
        group = generics.get_object_or_404(StudyGroup, pk=self.kwargs["pk"])
        user = self.request.user

        # Ensure user is a member
        if not group.memberships.filter(user=user).exists():
            GroupMembership.objects.create(group=group, user=user, role=GroupMembership.Role.MEMBER)

        post = serializer.save(group=group, author=user)

        # Phase 21: KU AI inside groups
        body = post.content
        if "@ai" in body.lower() or "@ku-ai" in body.lower():
            ai_user, _ = User.objects.get_or_create(
                username="ku.ai",
                defaults={"email": "ai@ku.ac.ug", "role": User.Role.STAFF, "first_name": "KU", "last_name": "AI Assistant"},
            )
            query = body.replace("@ai", "").replace("@ku-ai", "").strip()
            ai_text = (
                f"**KU AI Study Note:** Regarding your group discussion query on *{query}*:\n"
                f"At Kampala University, study cohorts are encouraged to cross-reference the course outline and recommended textbooks in the university library. "
                f"Make sure to verify lecture notes with your course coordinator before final submissions."
            )
            GroupPost.objects.create(
                group=group,
                author=ai_user,
                content=ai_text,
                is_ai_response=True,
            )


class ReportCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = CreateReportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        reported_user = None
        if data.get("reported_username"):
            reported_user = User.objects.filter(username__iexact=data["reported_username"].strip()).first()

        report = ModerationReport.objects.create(
            reporter=request.user,
            reported_user=reported_user,
            target_type=data["target_type"],
            target_id=data["target_id"],
            reason=data["reason"],
            details=data["details"],
            status=ModerationReport.Status.PENDING,
        )
        return ok(ModerationReportSerializer(report).data, "Report submitted to campus moderation committee", status=201)


class ModerationReportViewSet(viewsets.ModelViewSet):
    permission_classes = [IsStaffRole]
    serializer_class = ModerationReportSerializer
    queryset = ModerationReport.objects.select_related("reporter", "reported_user", "reviewed_by").order_by("-created_at")

    def perform_update(self, serializer):
        serializer.save(reviewed_by=self.request.user)

    @action(detail=True, methods=["post"], url_path="resolve")
    def resolve(self, request, pk=None):
        report = self.get_object()
        report.status = ModerationReport.Status.RESOLVED
        report.moderator_notes = request.data.get("moderator_notes", "Action taken by moderator.")
        report.reviewed_by = request.user
        report.save(update_fields=["status", "moderator_notes", "reviewed_by", "updated_at"])
        return ok(ModerationReportSerializer(report).data, "Report resolved")

    @action(detail=True, methods=["post"], url_path="dismiss")
    def dismiss(self, request, pk=None):
        report = self.get_object()
        report.status = ModerationReport.Status.DISMISSED
        report.moderator_notes = request.data.get("moderator_notes", "Dismissed - no policy breach found.")
        report.reviewed_by = request.user
        report.save(update_fields=["status", "moderator_notes", "reviewed_by", "updated_at"])
        return ok(ModerationReportSerializer(report).data, "Report dismissed")
