from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts import audit, presence
from apps.accounts.models import AuditLog
from apps.accounts.permissions import IsAdminRole
from apps.accounts.serializers import AuditLogSerializer
from apps.conversations.models import ChatSession
from apps.conversations.serializers import MessageSerializer as AiMessageSerializer
from apps.core.responses import ok
from apps.quizzes.models import Department, Quiz

from .models import MessageThread, ThreadUserState
from .serializers import DirectMessageSerializer, MessageThreadListSerializer

User = get_user_model()


class AdminActivityOverviewView(APIView):
    """Admin activity dashboard: user counts, live online users, and recent audit activities."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        users = list(User.objects.filter(is_active=True).select_related("student_profile"))
        online_users = []
        for u in users:
            prof = getattr(u, "student_profile", None)
            if presence.is_user_online(u, profile=prof):
                online_users.append(
                    {
                        "id": u.id,
                        "username": u.username,
                        "display_name": u.display_name,
                        "role": u.role,
                        "university": prof.university if prof else "",
                        "department": prof.department if prof else "",
                        "last_seen": prof.last_seen if prof else None,
                    }
                )

        deleted_msg_threads = set(
            MessageThread.objects.filter(is_deleted=True).values_list("id", flat=True)
        ) | set(
            ThreadUserState.objects.filter(is_deleted=True).values_list("thread_id", flat=True)
        )
        deleted_ai_count = ChatSession.objects.filter(is_deleted=True).count()
        logs = AuditLog.objects.select_related("actor").order_by("-created_at")[:25]

        return ok(
            {
                "stats": {
                    "total_users": len(users),
                    "online_users": len(online_users),
                    "total_groups": MessageThread.objects.filter(
                        thread_type=MessageThread.Type.GROUP, is_deleted=False
                    ).count(),
                    "active_threads": MessageThread.objects.filter(is_deleted=False).count(),
                    "active_ai_sessions": ChatSession.objects.filter(is_deleted=False).count(),
                    "total_quizzes": Quiz.objects.filter(is_active=True).count(),
                    "total_departments": Department.objects.filter(is_active=True).count(),
                    "recycle_bin_count": len(deleted_msg_threads) + deleted_ai_count,
                },
                "online_users_list": online_users,
                "recent_activities": AuditLogSerializer(logs, many=True).data,
            }
        )


class AdminThreadListView(APIView):
    """Admin read-only list of Messenger threads and groups."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        t_type = (request.query_params.get("type") or "all").strip().upper()
        q = (request.query_params.get("q") or "").strip()
        qs = (
            MessageThread.objects.filter(is_deleted=False)
            .prefetch_related(
                "participants",
                "participants__student_profile",
                "messages",
                "messages__sender",
                "read_states",
                "user_states",
                "group_invites",
                "group_invites__invitee",
            )
            .order_by("-last_message_at")
        )
        if t_type in (MessageThread.Type.GROUP, MessageThread.Type.DIRECT):
            qs = qs.filter(thread_type=t_type)
        if q:
            qs = qs.filter(
                Q(title__icontains=q)
                | Q(reason__icontains=q)
                | Q(participants__username__icontains=q)
                | Q(participants__first_name__icontains=q)
            ).distinct()
        return ok(MessageThreadListSerializer(qs[:100], many=True, context={"request_user": request.user}).data)


class AdminThreadDetailView(APIView):
    """Admin strictly read-only inspection of Messenger conversation messages."""

    permission_classes = [IsAdminRole]

    def get(self, request, pk):
        thread = generics.get_object_or_404(MessageThread, pk=pk)
        msgs = thread.messages.select_related("sender", "sender__student_profile").order_by("created_at")
        return ok(
            {
                "thread": MessageThreadListSerializer(thread, context={"request_user": request.user}).data,
                "messages": DirectMessageSerializer(msgs, many=True).data,
            }
        )


class AdminManageGroupView(APIView):
    """Admin group management (edit details, remove participant, or move group to Recycle Bin)."""

    permission_classes = [IsAdminRole]

    def patch(self, request, pk):
        thread = generics.get_object_or_404(MessageThread, pk=pk, thread_type=MessageThread.Type.GROUP)
        for field in ("title", "reason", "description"):
            if field in request.data and isinstance(request.data[field], str):
                setattr(thread, field, request.data[field].strip())
        thread.save()
        if "remove_username" in request.data:
            u = User.objects.filter(username__iexact=request.data["remove_username"].strip()).first()
            if u:
                thread.participants.remove(u)
        audit.record("admin.group_updated", actor=request.user, obj=thread, new={"title": thread.title}, request=request)
        return ok(MessageThreadListSerializer(thread, context={"request_user": request.user}).data, "Group updated")

    def delete(self, request, pk):
        thread = generics.get_object_or_404(MessageThread, pk=pk, thread_type=MessageThread.Type.GROUP)
        thread.is_deleted = True
        thread.deleted_at = timezone.now()
        thread.deleted_by = request.user
        thread.save(update_fields=["is_deleted", "deleted_at", "deleted_by"])
        audit.record("admin.group_recycled", actor=request.user, obj=thread, previous={"title": thread.title}, request=request)
        return ok(None, "Group moved to Recycle Bin")


class AdminRecycleBinListView(APIView):
    """Lists all user-cleared Messenger chats and KUCONNECT AI sessions temporarily stored for Admin review."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        items = []
        seen_threads = set()

        for st in (
            ThreadUserState.objects.filter(is_deleted=True)
            .select_related("thread", "user")
            .prefetch_related("thread__participants", "thread__messages")
            .order_by("-deleted_at", "-updated_at")
        ):
            t = st.thread
            seen_threads.add((t.id, st.user_id))
            title = t.title or ", ".join(p.display_name for p in t.participants.all()[:3]) or f"Thread #{t.id}"
            items.append(
                {
                    "kind": "messenger",
                    "item_id": f"{t.id}:{st.user_id}",
                    "thread_id": t.id,
                    "thread_type": t.thread_type,
                    "title": title,
                    "reason": t.reason,
                    "cleared_by": st.user.display_name,
                    "cleared_by_username": st.user.username,
                    "deleted_at": st.deleted_at or st.updated_at,
                    "message_count": t.messages.count(),
                }
            )

        for t in (
            MessageThread.objects.filter(is_deleted=True)
            .select_related("deleted_by")
            .prefetch_related("participants", "messages")
            .order_by("-deleted_at")
        ):
            if any(tid == t.id for tid, _ in seen_threads):
                continue
            title = t.title or ", ".join(p.display_name for p in t.participants.all()[:3]) or f"Thread #{t.id}"
            items.append(
                {
                    "kind": "messenger",
                    "item_id": f"{t.id}:0",
                    "thread_id": t.id,
                    "thread_type": t.thread_type,
                    "title": title,
                    "reason": t.reason,
                    "cleared_by": t.deleted_by.display_name if t.deleted_by else "User",
                    "cleared_by_username": t.deleted_by.username if t.deleted_by else "",
                    "deleted_at": t.deleted_at or t.created_at,
                    "message_count": t.messages.count(),
                }
            )

        for s in (
            ChatSession.objects.filter(is_deleted=True)
            .select_related("user", "deleted_by")
            .prefetch_related("messages")
            .order_by("-deleted_at", "-updated_at")
        ):
            actor = s.deleted_by or s.user
            items.append(
                {
                    "kind": "ai_chat",
                    "item_id": str(s.public_id),
                    "thread_id": None,
                    "thread_type": "AI_CHAT",
                    "title": s.title or f"AI Session {str(s.public_id)[:8]}",
                    "reason": s.category or "KUCONNECT AI",
                    "cleared_by": actor.display_name if actor else "User",
                    "cleared_by_username": actor.username if actor else "",
                    "deleted_at": s.deleted_at or s.updated_at,
                    "message_count": s.messages.filter(superseded=False).count(),
                }
            )

        items.sort(key=lambda x: x["deleted_at"] or timezone.now(), reverse=True)
        return ok(items)


class AdminRecycleBinDetailView(APIView):
    """Read-only inspection of messages inside a cleared chat in the Admin Recycle Bin."""

    permission_classes = [IsAdminRole]

    def get(self, request, kind, item_id):
        if kind == "ai_chat":
            session = generics.get_object_or_404(ChatSession, public_id=item_id, is_deleted=True)
            msgs = session.messages.filter(superseded=False).order_by("created_at")
            return ok(
                {
                    "kind": "ai_chat",
                    "title": session.title or "AI Session",
                    "messages": AiMessageSerializer(msgs, many=True).data,
                }
            )
        if kind == "messenger":
            thread_id = int(item_id.split(":")[0])
            thread = generics.get_object_or_404(MessageThread, pk=thread_id)
            msgs = thread.messages.select_related("sender", "sender__student_profile").order_by("created_at")
            return ok(
                {
                    "kind": "messenger",
                    "title": thread.title or f"Conversation #{thread.id}",
                    "messages": DirectMessageSerializer(msgs, many=True).data,
                }
            )
        return Response({"success": False, "message": "Invalid recycle bin item kind."}, status=400)


class AdminRecycleBinRestoreView(APIView):
    permission_classes = [IsAdminRole]

    def post(self, request, kind, item_id):
        if kind == "ai_chat":
            session = generics.get_object_or_404(ChatSession, public_id=item_id, is_deleted=True)
            session.is_deleted = False
            session.deleted_at = None
            session.deleted_by = None
            session.save(update_fields=["is_deleted", "deleted_at", "deleted_by"])
            audit.record("admin.recycle_restore_ai", actor=request.user, obj=session, request=request)
            return ok(None, "AI conversation restored")

        if kind == "messenger":
            parts = item_id.split(":")
            thread_id = int(parts[0])
            user_id = int(parts[1]) if len(parts) > 1 else 0
            thread = generics.get_object_or_404(MessageThread, pk=thread_id)
            thread.is_deleted = False
            thread.deleted_at = None
            thread.deleted_by = None
            thread.save(update_fields=["is_deleted", "deleted_at", "deleted_by"])
            if user_id:
                ThreadUserState.objects.filter(thread=thread, user_id=user_id).update(
                    is_deleted=False, deleted_at=None
                )
            else:
                ThreadUserState.objects.filter(thread=thread, is_deleted=True).update(
                    is_deleted=False, deleted_at=None
                )
            audit.record("admin.recycle_restore_messenger", actor=request.user, obj=thread, request=request)
            return ok(None, "Messenger chat restored")

        return Response({"success": False, "message": "Invalid recycle bin item kind."}, status=400)


class AdminRecycleBinPurgeView(APIView):
    permission_classes = [IsAdminRole]

    def delete(self, request, kind, item_id):
        if kind == "ai_chat":
            session = generics.get_object_or_404(ChatSession, public_id=item_id, is_deleted=True)
            session.delete()
            audit.record("admin.recycle_purge_ai", actor=request.user, previous={"public_id": item_id}, request=request)
            return ok(None, "AI conversation permanently deleted")

        if kind == "messenger":
            thread_id = int(item_id.split(":")[0])
            thread = generics.get_object_or_404(MessageThread, pk=thread_id)
            title = thread.title or f"Thread #{thread.id}"
            thread.delete()
            audit.record("admin.recycle_purge_messenger", actor=request.user, previous={"title": title}, request=request)
            return ok(None, "Messenger chat permanently deleted")

        return Response({"success": False, "message": "Invalid recycle bin item kind."}, status=400)
