from datetime import timedelta
import json
import math
import re

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db.models import Q
from django.utils import timezone
from rest_framework import generics
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import (
    BlockedUser,
    exclude_internal_for_viewer,
    internal_privileged_q,
    is_internal_privileged_user,
    mask_email,
)
from apps.accounts.throttling import PollRateThrottle
from apps.core.responses import ok

from .models import (
    ContactUnmaskGrant,
    DirectMessage,
    FriendPost,
    FriendPostComment,
    FriendPostPhoto,
    FriendPostVideoSlide,
    GroupInvite,
    MessageReaction,
    MessageThread,
    StarredMessage,
    ThreadReadState,
    ThreadUserState,
)
from .serializers import (
    DirectMessageSerializer,
    FriendPostCommentSerializer,
    FriendPostSerializer,
    GroupInviteSerializer,
    MessageThreadListSerializer,
    SendMessageSerializer,
    StartThreadSerializer,
)


def publish_system_friend_post(author, post_type: str, headline: str, caption: str = "") -> FriendPost:
    """Publish a 10-hour system update, upgrade, or quiz alert onto the Friend Post feed."""
    clean_type = post_type if post_type in FriendPost.PostType.values else FriendPost.PostType.SYSTEM_UPDATE
    return FriendPost.objects.create(
        author=author,
        post_type=clean_type,
        headline=(headline or "KUCONNECT Alert").strip()[:160],
        caption=(caption or "").strip()[:1000],
        expires_at=timezone.now() + timedelta(hours=10),
        is_active=True,
    )

User = get_user_model()

KUCONNECT_AI_CAPABILITIES = (
    "Here is what `@kuconnectai` can help your group with:\n"
    "1. **Project & Hackathon Collaboration**: Brainstorming ideas, breaking down tasks, architecture & troubleshooting for Web Programming, mobile/web apps, and Hackathons.\n"
    "2. **Coding & Database Fundamentals**: Simple working code & debugging in Python, JavaScript, HTML/CSS, Java, VB.NET, and SQL.\n"
    "3. **Kampala University Guidance**: Verified facts on tuition fees, admissions, courses, and campuses (Ggaba, Luwero, Jinja, Masaka, Mutundwe).\n\n"
    "Type `@kuconnectai` followed by your project question or task!"
)

_MENTION_RE = re.compile(r"@(?:kuconnectai|kuconnect|ku-ai|ku-bot|ai)\b", re.I)


def _match_group_auto_reply(cfg, body: str) -> str | None:
    rules = getattr(cfg, "group_ai_auto_reply_rules", None) or []
    low = (body or "").lower()
    for r in rules:
        if not isinstance(r, dict) or not r.get("enabled", True):
            continue
        kw = str(r.get("keyword") or "").strip().lower()
        reply = str(r.get("reply") or "").strip()
        if kw and reply and kw in low:
            return reply
    return None


def _answer_kuconnectai(thread, prompt_raw: str) -> str:
    from apps.chatbot.models import AISettings
    from apps.chatbot.orchestrator import get_provider, synthesize_focused_pdf_reply
    from apps.chatbot.providers import FallbackProvider, ProviderError
    from apps.knowledge_base.retrieval import search_document_chunks, search_public

    cfg = AISettings.load()
    if not getattr(cfg, "group_ai_enabled", True):
        return "Group @AI assistant is currently paused by the Knowledge Administrator."

    prompt = _MENTION_RE.sub("", prompt_raw).strip()
    lower = prompt.lower()
    if not prompt or any(p in lower for p in ("what can you do", "help me with", "capabilities")):
        return KUCONNECT_AI_CAPABILITIES

    doc_chunks = search_document_chunks(prompt, limit=3)
    hits = search_public(prompt, language="en", limit=2)
    if doc_chunks and (not hits or doc_chunks[0]["score"] >= 0.4):
        return synthesize_focused_pdf_reply(prompt, doc_chunks)
    if hits:
        top = hits[0].record
        reply_text = getattr(top, "answer", None) or getattr(top, "content", "")[:700]
        src = getattr(top, "source", None)
        if src:
            reply_text += f"\n\nSource: {src.name}"
        return reply_text

    provider = get_provider(cfg)
    if not isinstance(provider, FallbackProvider):
        group_ctx = f"Group: {thread.title or 'Study Chat'} | Focus/Reason: {thread.reason or 'General Study & Collaboration'}."
        sys_prompt = (
            "You are @kuconnectai, the AI project & study assistant inside KU Connect Messenger. "
            f"{group_ctx} "
            "Solve the specific project, coding (Python, JS, HTML/CSS, Java, VB.NET, SQL), or study task asked cleanly and concisely with practical steps or simple fundamental code. "
            "At the end, add one brief line noting what else @kuconnectai can help this group with (project tasks, coding/SQL debugging, or Kampala University info). "
            "Never invent official university fees, deadlines, or policies."
        )
        try:
            resp = provider.generate_response(
                [{"role": "user", "content": prompt}],
                {"system_prompt": sys_prompt, "sources": [], "language": "en", "temperature": 0.25, "max_tokens": 550},
            )
            return resp.text
        except ProviderError:
            pass

    return (
        f"I received your task for **{thread.title or 'this chat'}** ({thread.reason or 'Study Group'}).\n\n"
        + KUCONNECT_AI_CAPABILITIES
    )


class ThreadListView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [PollRateThrottle]

    def get(self, request):
        deleted_ids = set(
            ThreadUserState.objects.filter(user=request.user, is_deleted=True).values_list("thread_id", flat=True)
        )
        threads = (
            request.user.message_threads.filter(is_deleted=False)
            .exclude(id__in=deleted_ids)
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
        serializer = MessageThreadListSerializer(threads, many=True, context={"request_user": request.user})
        data = sorted(serializer.data, key=lambda t: (not t["is_pinned"],), reverse=False)
        return ok(data)


class StartThreadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = StartThreadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        target_username = data["recipient_username"].strip()
        try:
            recipient = User.objects.get(username__iexact=target_username, is_active=True)
        except User.DoesNotExist:
            return Response({"success": False, "message": f"User '{target_username}' not found"}, status=404)

        if is_internal_privileged_user(recipient) and not is_internal_privileged_user(request.user):
            return Response({"success": False, "message": f"User '{target_username}' not found"}, status=404)

        if BlockedUser.objects.filter(
            Q(blocker=request.user, blocked=recipient) | Q(blocker=recipient, blocked=request.user)
        ).exists():
            return Response({"success": False, "message": "Messaging is blocked between these accounts."}, status=403)

        if hasattr(recipient, "student_profile") and not recipient.student_profile.allow_direct_messages:
            if request.user.role not in (User.Role.ADMIN, User.Role.STAFF):
                return Response(
                    {"success": False, "message": "This student does not accept direct messages."},
                    status=403,
                )

        existing = (
            MessageThread.objects.filter(thread_type__in=[MessageThread.Type.DIRECT, MessageThread.Type.CLASSMATES])
            .filter(participants=request.user)
            .filter(participants=recipient)
            .first()
        )

        if not existing:
            thread = MessageThread.objects.create(
                thread_type=data.get("thread_type", MessageThread.Type.DIRECT),
                title=f"{request.user.username} & {recipient.username}",
                created_by=request.user,
            )
            thread.participants.add(request.user, recipient)
        else:
            thread = existing
            ThreadUserState.objects.filter(thread=thread, user=request.user).update(is_deleted=False, is_archived=False)

        clean_msg = (data.get("message") or "").strip()
        if not clean_msg:
            return ok({"thread_id": thread.id, "message": None}, "Conversation opened", status=200)

        msg = DirectMessage.objects.create(
            thread=thread,
            sender=request.user,
            body=clean_msg,
        )
        thread.last_message_at = timezone.now()
        thread.save(update_fields=["last_message_at"])

        read_state, _ = ThreadReadState.objects.get_or_create(thread=thread, user=request.user)
        read_state.last_read_message = msg
        read_state.save()

        return ok(
            {
                "thread_id": thread.id,
                "message": DirectMessageSerializer(msg, context={"request_user": request.user}).data,
            },
            "Conversation started",
            status=201,
        )


class CreateGroupThreadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        title = (request.data.get("title") or "").strip()
        reason = (request.data.get("reason") or "").strip()
        description = (request.data.get("description") or "").strip()
        thread_type = MessageThread.Type.GROUP
        usernames = request.data.get("participants") or []
        if not title:
            return Response({"success": False, "message": "Group name is required."}, status=400)

        thread = MessageThread.objects.create(
            thread_type=thread_type,
            title=title[:150],
            reason=reason[:200],
            description=description[:300],
            avatar_color=request.data.get("avatar_color") or "#4b6bfb",
            created_by=request.user,
        )
        thread.participants.add(request.user)
        invited_count = 0
        if isinstance(usernames, list) and usernames:
            blocked_ids = set(
                BlockedUser.objects.filter(blocker=request.user).values_list("blocked_id", flat=True)
            ) | set(
                BlockedUser.objects.filter(blocked=request.user).values_list("blocker_id", flat=True)
            )
            users = User.objects.filter(username__in=usernames, is_active=True).exclude(
                id__in=blocked_ids | {request.user.id}
            )
            users = exclude_internal_for_viewer(users, request.user)
            for u in users:
                GroupInvite.objects.update_or_create(
                    thread=thread,
                    invitee=u,
                    defaults={
                        "inviter": request.user,
                        "status": GroupInvite.Status.PENDING,
                        "responded_at": None,
                    },
                )
                invited_count += 1

        initial_msg = (request.data.get("initial_message") or "").strip()
        if initial_msg:
            DirectMessage.objects.create(thread=thread, sender=request.user, body=initial_msg)

        thread_data = MessageThreadListSerializer(thread, context={"request_user": request.user}).data
        msg = (
            "Group created. Invitations sent to selected members."
            if invited_count > 0
            else "Group thread created"
        )
        return ok(thread_data, msg, status=201)


class ThreadMessagesView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [PollRateThrottle]

    def get(self, request, pk):
        thread = generics.get_object_or_404(MessageThread, pk=pk)
        if not thread.participants.filter(id=request.user.id).exists():
            return Response({"success": False, "message": "Access denied to thread"}, status=403)

        messages = (
            thread.messages.exclude(deleted_for_users=request.user)
            .select_related("sender", "sender__student_profile", "reply_to", "reply_to__sender")
            .prefetch_related("reactions", "reactions__user")
            .order_by("created_at")
        )
        starred_ids = set(
            StarredMessage.objects.filter(user=request.user, message__thread=thread).values_list("message_id", flat=True)
        )
        other_read_max_id = 0
        other_states = ThreadReadState.objects.filter(thread=thread).exclude(user=request.user).select_related("user__student_profile")
        for st in other_states:
            prof = getattr(st.user, "student_profile", None)
            if prof and not prof.read_receipts_enabled:
                continue
            if st.last_read_message_id and st.last_read_message_id > other_read_max_id:
                other_read_max_id = st.last_read_message_id

        from apps.accounts import presence

        other_online = any(
            presence.is_user_online(p, profile=getattr(p, "student_profile", None))
            for p in thread.participants.exclude(id=request.user.id).select_related("student_profile")
        )

        serializer = DirectMessageSerializer(
            messages,
            many=True,
            context={
                "request_user": request.user,
                "starred_ids": starred_ids,
                "other_read_max_id": other_read_max_id,
                "other_online": other_online,
            },
        )
        return ok(serializer.data)


class SendMessageView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request, pk):
        from apps.accounts import roles
        from apps.chatbot.models import AISettings

        thread = generics.get_object_or_404(MessageThread, pk=pk)
        if not thread.participants.filter(id=request.user.id).exists():
            return Response({"success": False, "message": "Access denied to thread"}, status=403)

        from apps.accounts.models import StudentProfile

        prof = StudentProfile.objects.filter(user=request.user).only("muted_until").first()
        if prof and prof.muted_until and prof.muted_until > timezone.now():
            return Response({"success": False, "message": "Your messaging access is temporarily muted by a moderator."}, status=403)

        if thread.is_locked and request.user.role not in roles.MODERATION_ROLES:
            return Response({"success": False, "message": "This thread has been locked by a moderator."}, status=403)

        if (
            thread.is_readonly_announcements
            and thread.created_by_id != request.user.id
            and request.user.role not in (roles.ADMIN_ROLES | {roles.LECTURER, roles.TEACHER, roles.STAFF})
        ):
            return Response({"success": False, "message": "This official class channel is read-only announcements."}, status=403)

        file_obj = request.FILES.get("attachment")
        raw_data = request.data.copy() if hasattr(request.data, "copy") else dict(request.data)
        if isinstance(raw_data.get("metadata"), str):
            try:
                raw_data["metadata"] = json.loads(raw_data["metadata"])
            except ValueError:
                raw_data["metadata"] = {}

        serializer = SendMessageSerializer(data=raw_data)
        serializer.is_valid(raise_exception=True)
        body = (serializer.validated_data.get("body") or "").strip()
        msg_type = serializer.validated_data.get("message_type") or DirectMessage.MessageType.TEXT
        metadata = serializer.validated_data.get("metadata") or {}
        reply_to_id = serializer.validated_data.get("reply_to_id")

        reply_to_obj = None
        if reply_to_id:
            reply_to_obj = thread.messages.filter(id=reply_to_id).first()

        if not body and not file_obj and msg_type == DirectMessage.MessageType.TEXT:
            return Response({"success": False, "message": "Message body or attachment is required."}, status=400)

        if file_obj:
            mime = (getattr(file_obj, "content_type", "") or "").lower()
            max_bytes = 25 * 1024 * 1024 if mime.startswith("video/") else 15 * 1024 * 1024
            if file_obj.size > max_bytes:
                return Response({"success": False, "message": "Attachment is too large (max 25 MB for compressed video, 15 MB otherwise)."}, status=400)
            if msg_type == DirectMessage.MessageType.TEXT:
                if mime.startswith("image/"):
                    msg_type = DirectMessage.MessageType.IMAGE
                elif mime.startswith("audio/"):
                    msg_type = DirectMessage.MessageType.AUDIO
                elif mime.startswith("video/"):
                    msg_type = DirectMessage.MessageType.VIDEO
                else:
                    msg_type = DirectMessage.MessageType.FILE

        msg = DirectMessage.objects.create(
            thread=thread,
            sender=request.user,
            reply_to=reply_to_obj,
            message_type=msg_type,
            body=body,
            attachment=file_obj,
            attachment_name=file_obj.name if file_obj else "",
            attachment_mime=getattr(file_obj, "content_type", "") if file_obj else "",
            attachment_size=file_obj.size if file_obj else None,
            metadata=metadata,
            is_ai_response=serializer.validated_data.get("is_ai_response", False),
        )

        now = timezone.now()
        thread.last_message_at = now
        thread.save(update_fields=["last_message_at"])
        ThreadUserState.objects.filter(thread=thread).update(is_deleted=False)

        read_state, _ = ThreadReadState.objects.get_or_create(thread=thread, user=request.user)
        read_state.last_read_message = msg
        read_state.save()

        # Clear typing indicator for sender
        cache.delete(f"typing:{thread.id}:{request.user.id}")

        ai_reply_data = None
        cfg = AISettings.load()
        if getattr(cfg, "group_ai_enabled", True):
            if _MENTION_RE.search(body):
                reply_text = _answer_kuconnectai(thread, body)
                ai_msg = DirectMessage.objects.create(
                    thread=thread,
                    sender=request.user,
                    body=f"[@kuconnectai]: {reply_text}",
                    is_ai_response=True,
                )
                ai_reply_data = DirectMessageSerializer(ai_msg, context={"request_user": request.user}).data
            elif thread.thread_type in (MessageThread.Type.GROUP, MessageThread.Type.CAMPUS_CHANNEL):
                rule_reply = _match_group_auto_reply(cfg, body)
                if rule_reply:
                    ai_msg = DirectMessage.objects.create(
                        thread=thread,
                        sender=request.user,
                        body=f"[@kuconnectai Auto-Reply]: {rule_reply}",
                        is_ai_response=True,
                    )
                    ai_reply_data = DirectMessageSerializer(ai_msg, context={"request_user": request.user}).data

        return ok(
            {
                "message": DirectMessageSerializer(msg, context={"request_user": request.user}).data,
                "ai_reply": ai_reply_data,
            },
            "Message sent",
            status=201,
        )


class MarkThreadReadView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [PollRateThrottle]

    def post(self, request, pk):
        thread = generics.get_object_or_404(MessageThread, pk=pk)
        if not thread.participants.filter(id=request.user.id).exists():
            return Response({"success": False, "message": "Access denied"}, status=403)

        latest = thread.messages.order_by("-id").first()
        if latest:
            read_state, _ = ThreadReadState.objects.get_or_create(thread=thread, user=request.user)
            read_state.last_read_message = latest
            read_state.save()

        return ok({"thread_id": thread.id}, "Marked as read")


class UnreadMessagesCountView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [PollRateThrottle]

    def get(self, request):
        count = 0
        deleted_ids = set(
            ThreadUserState.objects.filter(user=request.user, is_deleted=True).values_list("thread_id", flat=True)
        )
        threads = request.user.message_threads.filter(is_deleted=False).exclude(id__in=deleted_ids).prefetch_related("messages", "read_states")
        for t in threads:
            rs = t.read_states.filter(user=request.user).first()
            if not rs or not rs.last_read_message_id:
                count += t.messages.exclude(sender=request.user).count()
            else:
                count += t.messages.exclude(sender=request.user).filter(id__gt=rs.last_read_message_id).count()
        return ok({"unread_count": count})


class ThreadPreferencesView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        thread = generics.get_object_or_404(MessageThread, pk=pk)
        if not thread.participants.filter(id=request.user.id).exists():
            return Response({"success": False, "message": "Access denied"}, status=403)
        state, _ = ThreadUserState.objects.get_or_create(thread=thread, user=request.user)
        for field in ("is_muted", "is_pinned", "is_archived", "is_marked", "is_favourite", "tts_auto_read", "tts_speed"):
            if field in request.data:
                setattr(state, field, request.data[field])
        if "mute_hours" in request.data:
            try:
                hours = float(request.data.get("mute_hours") or 0)
            except (TypeError, ValueError):
                hours = 0
            if hours > 0:
                state.muted_until = timezone.now() + timedelta(hours=min(hours, 168))
                state.is_muted = True
            else:
                state.muted_until = None
                state.is_muted = False
        elif "is_muted" in request.data and not request.data["is_muted"]:
            state.muted_until = None
        state.save()
        return ok(
            {
                "thread_id": thread.id,
                "is_muted": bool(state.is_muted or (state.muted_until and state.muted_until > timezone.now())),
                "muted_until": state.muted_until.isoformat() if state.muted_until and state.muted_until > timezone.now() else None,
                "is_pinned": state.is_pinned,
                "is_archived": state.is_archived,
                "is_marked": state.is_marked,
                "is_favourite": state.is_favourite,
                "tts_auto_read": state.tts_auto_read,
                "tts_speed": state.tts_speed,
            },
            "Thread preferences updated",
        )


class DeleteThreadView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        thread = generics.get_object_or_404(MessageThread, pk=pk)
        if not thread.participants.filter(id=request.user.id).exists():
            return Response({"success": False, "message": "Access denied"}, status=403)
        now = timezone.now()
        state, _ = ThreadUserState.objects.get_or_create(thread=thread, user=request.user)
        state.is_deleted = True
        state.deleted_at = now
        state.save(update_fields=["is_deleted", "deleted_at", "updated_at"])

        participant_ids = set(thread.participants.values_list("id", flat=True))
        deleted_for_ids = set(
            ThreadUserState.objects.filter(thread=thread, is_deleted=True).values_list("user_id", flat=True)
        )
        if (
            (thread.created_by_id == request.user.id and request.query_params.get("permanent") == "true")
            or (participant_ids and participant_ids.issubset(deleted_for_ids))
        ):
            thread.is_deleted = True
            thread.deleted_at = now
            thread.deleted_by = request.user
            thread.save(update_fields=["is_deleted", "deleted_at", "deleted_by"])

        return ok(None, "Conversation moved to Recycle Bin")


class ThreadSettingsView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        thread = generics.get_object_or_404(MessageThread, pk=pk)
        if not thread.participants.filter(id=request.user.id).exists():
            return Response({"success": False, "message": "Access denied"}, status=403)
        if "title" in request.data and request.data["title"].strip():
            thread.title = request.data["title"].strip()[:150]
        if "reason" in request.data:
            thread.reason = (request.data["reason"] or "").strip()[:200]
        if "description" in request.data:
            thread.description = request.data["description"].strip()[:300]
        if "avatar_color" in request.data:
            thread.avatar_color = request.data["avatar_color"][:20]
        thread.save()
        if "add_username" in request.data and (request.data["add_username"] or "").strip():
            target_uname = request.data["add_username"].strip()
            u = exclude_internal_for_viewer(
                User.objects.filter(username__iexact=target_uname, is_active=True),
                request.user,
            ).first()
            if u and u.id != request.user.id:
                is_blocked = BlockedUser.objects.filter(
                    Q(blocker=request.user, blocked=u) | Q(blocker=u, blocked=request.user)
                ).exists()
                already_in = thread.participants.filter(id=u.id).exists()
                if not is_blocked and not already_in:
                    if thread.thread_type == MessageThread.Type.GROUP:
                        GroupInvite.objects.update_or_create(
                            thread=thread,
                            invitee=u,
                            defaults={
                                "inviter": request.user,
                                "status": GroupInvite.Status.PENDING,
                                "responded_at": None,
                            },
                        )
                    else:
                        thread.participants.add(u)
        if "remove_username" in request.data:
            u = User.objects.filter(username__iexact=request.data["remove_username"].strip()).first()
            if u and u.id != thread.created_by_id:
                thread.participants.remove(u)
        return ok(MessageThreadListSerializer(thread, context={"request_user": request.user}).data, "Thread settings saved")


class GroupInviteListView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [PollRateThrottle]

    def get(self, request):
        qs = (
            GroupInvite.objects.filter(invitee=request.user, status=GroupInvite.Status.PENDING)
            .select_related("thread", "inviter")
            .prefetch_related("thread__participants")
        )
        return ok(GroupInviteSerializer(qs, many=True).data)


class RespondGroupInviteView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        invite = generics.get_object_or_404(
            GroupInvite, pk=pk, invitee=request.user, status=GroupInvite.Status.PENDING
        )
        action = (request.data.get("action") or "").strip().lower()
        if action == "accept":
            invite.status = GroupInvite.Status.ACCEPTED
            invite.responded_at = timezone.now()
            invite.save(update_fields=["status", "responded_at"])
            invite.thread.participants.add(request.user)
            ThreadUserState.objects.filter(thread=invite.thread, user=request.user).update(
                is_deleted=False, is_archived=False
            )
            return ok(
                {
                    "invite_id": invite.id,
                    "status": invite.status,
                    "thread": MessageThreadListSerializer(
                        invite.thread, context={"request_user": request.user}
                    ).data,
                },
                "Group chat invitation accepted",
            )
        if action == "decline":
            invite.status = GroupInvite.Status.DECLINED
            invite.responded_at = timezone.now()
            invite.save(update_fields=["status", "responded_at"])
            return ok({"invite_id": invite.id, "status": invite.status}, "Group chat invitation declined")
        return Response({"success": False, "message": "Action must be 'accept' or 'decline'."}, status=400)


class ToggleStarMessageView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        msg = generics.get_object_or_404(DirectMessage, pk=pk)
        if not msg.thread.participants.filter(id=request.user.id).exists():
            return Response({"success": False, "message": "Access denied"}, status=403)
        existing = StarredMessage.objects.filter(user=request.user, message=msg).first()
        if existing:
            existing.delete()
            return ok({"message_id": msg.id, "is_starred": False}, "Removed from Starred")
        StarredMessage.objects.create(user=request.user, message=msg)
        return ok({"message_id": msg.id, "is_starred": True}, "Added to Starred")


class VotePollView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        msg = generics.get_object_or_404(DirectMessage, pk=pk, message_type=DirectMessage.MessageType.POLL)
        if not msg.thread.participants.filter(id=request.user.id).exists():
            return Response({"success": False, "message": "Access denied"}, status=403)
        option_index = request.data.get("option_index")
        meta = dict(msg.metadata or {})
        options = list(meta.get("options") or [])
        if not isinstance(option_index, int) or option_index < 0 or option_index >= len(options):
            return Response({"success": False, "message": "Invalid poll option."}, status=400)
        for opt in options:
            voters = list(opt.get("voters") or [])
            if request.user.username in voters:
                voters.remove(request.user.username)
            opt["voters"] = voters
        options[option_index]["voters"] = list(options[option_index].get("voters") or []) + [request.user.username]
        meta["options"] = options
        msg.metadata = meta
        msg.save(update_fields=["metadata"])
        return ok(DirectMessageSerializer(msg, context={"request_user": request.user}).data, "Vote recorded")


class StarredMessagesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        starred = (
            StarredMessage.objects.filter(user=request.user)
            .select_related("message", "message__sender", "message__sender__student_profile", "message__thread")
            .order_by("-created_at")
        )
        msgs = [s.message for s in starred]
        starred_ids = {m.id for m in msgs}
        return ok(
            DirectMessageSerializer(
                msgs, many=True, context={"request_user": request.user, "starred_ids": starred_ids}
            ).data
        )


class SharedResourcesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        msgs = (
            DirectMessage.objects.filter(
                thread__participants=request.user,
                message_type__in=[DirectMessage.MessageType.FILE, DirectMessage.MessageType.STUDY_INVITE],
            )
            .select_related("sender", "sender__student_profile", "thread")
            .order_by("-created_at")[:100]
        )
        return ok(DirectMessageSerializer(msgs, many=True, context={"request_user": request.user}).data)


class MediaLibraryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        msgs = (
            DirectMessage.objects.filter(
                thread__participants=request.user,
                message_type=DirectMessage.MessageType.IMAGE,
            )
            .select_related("sender", "sender__student_profile", "thread")
            .order_by("-created_at")[:100]
        )
        return ok(DirectMessageSerializer(msgs, many=True, context={"request_user": request.user}).data)


class GlobalMessageSearchView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        q = (request.query_params.get("q") or "").strip()
        if len(q) < 2:
            return ok([])
        msgs = (
            DirectMessage.objects.filter(thread__participants=request.user)
            .filter(
                Q(body__icontains=q)
                | Q(attachment_name__icontains=q)
                | Q(sender__username__icontains=q)
                | Q(sender__first_name__icontains=q)
                | Q(sender__last_name__icontains=q)
            )
            .select_related("sender", "sender__student_profile", "thread")
            .order_by("-created_at")[:40]
        )
        return ok(DirectMessageSerializer(msgs, many=True, context={"request_user": request.user}).data)


class TypingIndicatorView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [PollRateThrottle]

    def post(self, request, pk):
        thread = generics.get_object_or_404(MessageThread, pk=pk)
        if not thread.participants.filter(id=request.user.id).exists():
            return Response({"success": False, "message": "Access denied"}, status=403)
        prof = getattr(request.user, "student_profile", None)
        if prof and not prof.typing_indicators_enabled:
            return ok({"typing": []})
        is_typing = bool(request.data.get("is_typing", True))
        key = f"typing:{thread.id}:{request.user.id}"
        if is_typing:
            cache.set(key, request.user.display_name, timeout=7)
        else:
            cache.delete(key)
        return ok({"ok": True})

    def get(self, request, pk):
        thread = generics.get_object_or_404(MessageThread, pk=pk)
        if not thread.participants.filter(id=request.user.id).exists():
            return Response({"success": False, "message": "Access denied"}, status=403)
        typers = []
        for p in thread.participants.exclude(id=request.user.id):
            val = cache.get(f"typing:{thread.id}:{p.id}")
            if val:
                typers.append(val)
        return ok({"typing": typers})


class AudioRoomView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk=None):
        active_rooms = []
        for t in request.user.message_threads.all():
            members = cache.get(f"audio_room:{t.id}") or []
            if members:
                active_rooms.append({"thread_id": t.id, "title": t.title or "Study Audio Room", "participants": members})
        return ok(active_rooms)

    def post(self, request, pk):
        thread = generics.get_object_or_404(MessageThread, pk=pk)
        if not thread.participants.filter(id=request.user.id).exists():
            return Response({"success": False, "message": "Access denied"}, status=403)
        action = request.data.get("action") or "join"
        key = f"audio_room:{thread.id}"
        members = list(cache.get(key) or [])
        entry = {"username": request.user.username, "display_name": request.user.display_name}
        members = [m for m in members if m["username"] != request.user.username]
        if action == "join":
            members.append(entry)
            cache.set(key, members, timeout=3600)
            if request.data.get("announce"):
                DirectMessage.objects.create(
                    thread=thread,
                    sender=request.user,
                    message_type=DirectMessage.MessageType.AUDIO_CALL,
                    body=f"{request.user.display_name} started a live Study Audio Room.",
                )
        else:
            if members:
                cache.set(key, members, timeout=3600)
            else:
                cache.delete(key)
        return ok({"thread_id": thread.id, "participants": members})


class StaffClassChannelView(APIView):
    def get_permissions(self):
        from apps.accounts.permissions import IsTeachingStaff
        return [IsTeachingStaff()]

    def post(self, request):
        from apps.accounts import roles
        from apps.quizzes.models import Course, CourseEnrollment

        title = (request.data.get("title") or "").strip()[:150]
        course_id = request.data.get("course_id") or None
        is_readonly = bool(request.data.get("is_readonly_announcements", False))
        description = (request.data.get("description") or "").strip()[:300]
        if not title:
            return Response({"success": False, "message": "Channel title is required."}, status=400)

        course = None
        inst_type = (request.data.get("institution_type") or "UNIVERSITY").strip().upper()
        if course_id:
            course = generics.get_object_or_404(Course, pk=course_id)
            if request.user.role not in roles.ADMIN_ROLES and not course.instructors.filter(id=request.user.id).exists():
                return Response({"success": False, "message": "You can only create channels for your assigned courses."}, status=403)
            inst_type = course.institution_type

        thread = MessageThread.objects.create(
            thread_type=MessageThread.Type.CAMPUS_CHANNEL,
            title=title,
            reason="Official Class Announcements" if is_readonly else "Class Q&A Channel",
            description=description,
            created_by=request.user,
            course=course,
            institution_type=inst_type if inst_type in ("UNIVERSITY", "SECONDARY") else "UNIVERSITY",
            is_readonly_announcements=is_readonly,
        )
        thread.participants.add(request.user)
        ThreadUserState.objects.get_or_create(thread=thread, user=request.user)

        enrolled_count = 0
        if course:
            student_ids = list(
                CourseEnrollment.objects.filter(course=course, status=CourseEnrollment.Status.ACTIVE).values_list("student_id", flat=True)
            )
            if student_ids:
                students = User.objects.filter(id__in=student_ids, is_active=True)
                thread.participants.add(*students)
                for st_user in students:
                    ThreadUserState.objects.get_or_create(thread=thread, user=st_user)
                enrolled_count = len(student_ids)

        DirectMessage.objects.create(
            thread=thread,
            sender=request.user,
            body=(
                f"Official Class Announcements channel '{title}' created (read-only for students)."
                if is_readonly
                else f"Class Q&A channel '{title}' opened by {request.user.display_name}."
            ),
        )
        return ok(
            {
                "thread": MessageThreadListSerializer(thread, context={"request_user": request.user}).data,
                "enrolled_added": enrolled_count,
            },
            "Class channel created",
            status=201,
        )


class MessageReportCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        from .models import MessageReport

        msg = generics.get_object_or_404(DirectMessage, pk=pk)
        if not msg.thread.participants.filter(id=request.user.id).exists():
            return Response({"success": False, "message": "Access denied"}, status=403)
        reason = (request.data.get("reason") or "INAPPROPRIATE").strip()[:80]
        details = (request.data.get("details") or "").strip()[:1000]
        rep = MessageReport.objects.create(
            message=msg,
            reporter=request.user,
            reported_user=msg.sender,
            reason=reason,
            details=details,
        )
        return ok({"id": rep.id, "status": rep.status}, "Message reported to Moderators", status=201)


class ModeratorMessageReportView(APIView):
    def get_permissions(self):
        from apps.accounts.permissions import IsModeratorRole
        return [IsModeratorRole()]

    def get(self, request):
        from .models import MessageReport

        rows = MessageReport.objects.select_related("message", "message__thread", "reporter", "reported_user", "reviewed_by").all()[:60]
        return ok(
            [
                {
                    "id": r.id,
                    "thread_id": r.message.thread_id,
                    "thread_title": r.message.thread.title or f"Thread #{r.message.thread_id}",
                    "thread_locked": r.message.thread.is_locked,
                    "message_id": r.message_id,
                    "message_body": (r.message.body or r.message.attachment_name)[:300],
                    "reporter": r.reporter.username,
                    "reported_user_id": r.reported_user_id,
                    "reported_username": r.reported_user.username if r.reported_user else "",
                    "reason": r.reason,
                    "details": r.details,
                    "status": r.status,
                    "moderator_notes": r.moderator_notes,
                    "reviewed_by": r.reviewed_by.username if r.reviewed_by else "",
                    "created_at": r.created_at,
                }
                for r in rows
            ]
        )

    def patch(self, request, pk):
        from apps.accounts import audit
        from .models import MessageReport

        rep = generics.get_object_or_404(MessageReport, pk=pk)
        next_status = (request.data.get("status") or "RESOLVED").strip().upper()
        if next_status not in MessageReport.Status.values:
            return Response({"success": False, "message": "Invalid status."}, status=400)
        rep.status = next_status
        rep.moderator_notes = (request.data.get("moderator_notes") or rep.moderator_notes).strip()[:1000]
        rep.reviewed_by = request.user
        rep.save(update_fields=["status", "moderator_notes", "reviewed_by", "updated_at"])
        audit.record("moderator.message_report_reviewed", actor=request.user, obj=rep, new={"status": next_status}, request=request)
        return ok({"id": rep.id, "status": rep.status}, "Report updated")


class ModeratorThreadActionView(APIView):
    def get_permissions(self):
        from apps.accounts.permissions import IsModeratorRole
        return [IsModeratorRole()]

    def post(self, request, pk):
        from apps.accounts import audit

        thread = generics.get_object_or_404(MessageThread, pk=pk)
        action_name = (request.data.get("action") or "").strip().lower()
        if action_name == "lock":
            thread.is_locked = True
            thread.save(update_fields=["is_locked"])
        elif action_name == "unlock":
            thread.is_locked = False
            thread.save(update_fields=["is_locked"])
        elif action_name == "delete":
            thread.is_deleted = True
            thread.deleted_at = timezone.now()
            thread.deleted_by = request.user
            thread.save(update_fields=["is_deleted", "deleted_at", "deleted_by"])
        else:
            return Response({"success": False, "message": "Use lock, unlock, or delete."}, status=400)
        audit.record(f"moderator.thread_{action_name}", actor=request.user, obj=thread, request=request)
        return ok({"thread_id": thread.id, "is_locked": thread.is_locked, "is_deleted": thread.is_deleted}, f"Thread {action_name}ed")


class DeleteMessageView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        from apps.accounts import roles

        msg = generics.get_object_or_404(DirectMessage.objects.select_related("thread"), pk=pk)
        if not msg.thread.participants.filter(id=request.user.id).exists():
            return Response({"success": False, "message": "Access denied."}, status=403)

        scope = (request.data.get("scope") or "me").strip().lower()
        if scope == "everyone":
            if msg.sender_id != request.user.id and request.user.role not in roles.MODERATION_ROLES:
                return Response({"success": False, "message": "Only the message writer can delete for everyone."}, status=403)
            if msg.attachment:
                msg.attachment.delete(save=False)
            msg.deleted_for_everyone = True
            msg.body = ""
            msg.attachment_name = ""
            msg.attachment_mime = ""
            msg.attachment_size = None
            msg.metadata = {}
            msg.save()
            return ok(DirectMessageSerializer(msg, context={"request_user": request.user}).data, "Message deleted for everyone")

        msg.deleted_for_users.add(request.user)
        return ok({"id": msg.id, "scope": "me"}, "Message removed for you")


class FriendPostListCreateView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [PollRateThrottle]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request):
        now = timezone.now()
        # Any registered user in the application can view active non-expired Friend Posts
        # (excluding personal status updates authored by internal staff/admin roles).
        qs = (
            FriendPost.objects.filter(is_active=True, expires_at__gt=now)
            .select_related("author", "author__student_profile")
            .prefetch_related("photos", "video_slides", "comments", "comments__author")
            .distinct()
            .order_by("-created_at")
        )
        if not is_internal_privileged_user(request.user):
            qs = qs.exclude(Q(post_type=FriendPost.PostType.USER_STATUS) & internal_privileged_q("author__"))
        return ok(FriendPostSerializer(qs[:60], many=True, context={"request_user": request.user}).data)

    def post(self, request):
        headline = (request.data.get("headline") or "").strip()[:160]
        caption = (request.data.get("caption") or "").strip()[:1000]
        photos = request.FILES.getlist("photos")
        video = request.FILES.get("video")
        try:
            video_duration = max(0.0, float(request.data.get("video_duration_seconds") or 0.0))
        except (TypeError, ValueError):
            video_duration = 0.0

        if len(photos) > 5:
            return Response({"success": False, "message": "A Friend Post can have at most 5 photos."}, status=400)
        for ph in photos:
            if ph.size > 10 * 1024 * 1024:
                return Response({"success": False, "message": "Each photo must be 10 MB or smaller."}, status=400)
        if video:
            if video.size > 40 * 1024 * 1024:
                return Response({"success": False, "message": "Status video must be 40 MB or smaller."}, status=400)
            if video_duration > 180.0:
                return Response({"success": False, "message": "Status videos cannot exceed 3 minutes (180 seconds)."}, status=400)
        if not headline and not caption and not photos and not video:
            return Response({"success": False, "message": "Add a headline, caption, up to 5 photos, or a status video."}, status=400)

        post = FriendPost.objects.create(
            author=request.user,
            post_type=FriendPost.PostType.USER_STATUS,
            headline=headline or (caption[:120] if caption else ("Video Status Update" if video else "Photo Status Update")),
            caption=caption,
            video=video,
            video_duration_seconds=round(min(180.0, video_duration), 2) if video else 0.0,
            expires_at=timezone.now() + timedelta(hours=10),
            is_active=True,
        )
        for idx, ph in enumerate(photos, start=1):
            FriendPostPhoto.objects.create(post=post, image=ph, order=idx)

        if video:
            dur = min(180.0, video_duration) if video_duration > 0 else 60.0
            slide_count = min(3, max(1, math.ceil(dur / 60.0)))
            for idx in range(slide_count):
                start_s = float(idx * 60)
                end_s = round(min(dur, float((idx + 1) * 60)), 2)
                FriendPostVideoSlide.objects.create(
                    post=post,
                    order=idx + 1,
                    start_seconds=start_s,
                    end_seconds=end_s,
                )

        post = (
            FriendPost.objects.select_related("author", "author__student_profile")
            .prefetch_related("photos", "video_slides", "comments", "comments__author")
            .get(pk=post.pk)
        )
        return ok(
            FriendPostSerializer(post, context={"request_user": request.user}).data,
            "Friend Post published (expires in 10 hours)",
            status=201,
        )


class FriendPostDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        from apps.accounts import roles

        post = generics.get_object_or_404(FriendPost, pk=pk)
        if post.author_id != request.user.id and request.user.role not in roles.MODERATION_ROLES:
            return Response({"success": False, "message": "Only the post owner can delete this status."}, status=403)
        post.is_active = False
        post.save(update_fields=["is_active"])
        return ok({"id": post.id}, "Friend Post removed")


class FriendPostCommentView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        post = generics.get_object_or_404(FriendPost, pk=pk, is_active=True)
        if post.expires_at <= timezone.now():
            return Response({"success": False, "message": "This Friend Post has expired after 10 hours."}, status=410)
        body = (request.data.get("body") or "").strip()[:600]
        emoji = (request.data.get("emoji") or "").strip()[:16]
        if not body and not emoji:
            return Response({"success": False, "message": "Write a comment or pick an emoji reply."}, status=400)
        comment = FriendPostComment.objects.create(post=post, author=request.user, body=body, emoji=emoji)
        return ok(FriendPostCommentSerializer(comment).data, "Reply posted", status=201)


class ToggleReactionView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        msg = generics.get_object_or_404(DirectMessage.objects.select_related("thread"), pk=pk)
        if not msg.thread.participants.filter(id=request.user.id).exists():
            return Response({"success": False, "message": "Access denied."}, status=403)
        emoji = (request.data.get("emoji") or "").strip()[:16]
        if not emoji:
            return Response({"success": False, "message": "Emoji is required."}, status=400)
        existing = MessageReaction.objects.filter(message=msg, user=request.user, emoji=emoji).first()
        if existing:
            existing.delete()
        else:
            MessageReaction.objects.create(message=msg, user=request.user, emoji=emoji)
        msg = DirectMessage.objects.prefetch_related("reactions").get(pk=msg.pk)
        return ok(
            {"message_id": msg.id, "reactions": DirectMessageSerializer(msg, context={"request_user": request.user}).data["reactions"]},
            "Reaction updated",
        )


class TogglePinMessageView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        from apps.accounts import roles

        msg = generics.get_object_or_404(DirectMessage.objects.select_related("thread"), pk=pk)
        if not msg.thread.participants.filter(id=request.user.id).exists():
            return Response({"success": False, "message": "Access denied."}, status=403)
        if msg.thread.thread_type in (MessageThread.Type.GROUP, MessageThread.Type.CAMPUS_CHANNEL):
            allowed = (
                msg.thread.created_by_id == request.user.id
                or request.user.role in (roles.ADMIN_ROLES | roles.MODERATION_ROLES | roles.TEACHING_STAFF_ROLES)
            )
            if not allowed:
                return Response({"success": False, "message": "Only group admins, moderators, or lecturers can pin notices."}, status=403)
        msg.is_pinned = not msg.is_pinned
        msg.pinned_by = request.user if msg.is_pinned else None
        msg.save(update_fields=["is_pinned", "pinned_by"])
        return ok({"message_id": msg.id, "is_pinned": msg.is_pinned}, "Message pinned" if msg.is_pinned else "Message unpinned")


class ContactUnmaskView(APIView):
    """Per-chat contact unmasking: reveal phone strictly to one approved chat partner."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        peer_username = (request.data.get("peer_username") or "").strip()
        action_name = (request.data.get("action") or "").strip().lower()
        peer = exclude_internal_for_viewer(
            User.objects.filter(username__iexact=peer_username, is_active=True),
            request.user,
        ).first()
        if not peer or peer.id == request.user.id:
            return Response({"success": False, "message": "Valid chat peer username is required."}, status=404)

        if action_name == "request":
            grant, _ = ContactUnmaskGrant.objects.get_or_create(
                owner=peer,
                viewer=request.user,
                defaults={"status": ContactUnmaskGrant.Status.REQUESTED},
            )
            if grant.status == ContactUnmaskGrant.Status.REVOKED:
                grant.status = ContactUnmaskGrant.Status.REQUESTED
                grant.save(update_fields=["status", "updated_at"])
            return ok({"peer_username": peer.username, "status": grant.status}, "Contact unmask requested")

        if action_name == "approve":
            grant, _ = ContactUnmaskGrant.objects.update_or_create(
                owner=request.user,
                viewer=peer,
                defaults={"status": ContactUnmaskGrant.Status.APPROVED},
            )
            return ok({"peer_username": peer.username, "status": grant.status}, f"Your contact is now visible only to @{peer.username}")

        if action_name == "revoke":
            grant, _ = ContactUnmaskGrant.objects.update_or_create(
                owner=request.user,
                viewer=peer,
                defaults={"status": ContactUnmaskGrant.Status.REVOKED},
            )
            return ok({"peer_username": peer.username, "status": grant.status}, f"Your contact is masked again for @{peer.username}")

        return Response({"success": False, "message": "Action must be request, approve, or revoke."}, status=400)


class StudyDiscoveryView(APIView):
    """Match students with course-matched study partners and verified course/campus study groups."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        from apps.accounts.models import (
    BlockedUser,
    exclude_internal_for_viewer,
    internal_privileged_q,
    is_internal_privileged_user,
    mask_email,
)

        prof = getattr(request.user, "student_profile", None)
        my_dept = (prof.department or "").strip().lower() if prof else ""
        my_prog = (prof.programme or "").strip().lower() if prof else ""
        my_campus = (prof.campus or "").strip().lower() if prof else ""
        my_inst = (prof.institution_type or "UNIVERSITY").strip().upper() if prof else "UNIVERSITY"

        blocked_ids = set(
            BlockedUser.objects.filter(blocker=request.user).values_list("blocked_id", flat=True)
        ) | set(
            BlockedUser.objects.filter(blocked=request.user).values_list("blocker_id", flat=True)
        )

        peers_qs = (
            User.objects.filter(is_active=True)
            .exclude(id=request.user.id)
            .exclude(id__in=blocked_ids)
            .exclude(role__in=["ADMIN", "SUPERADMIN", "DEVELOPER"])
            .select_related("student_profile")
        )
        peers_qs = exclude_internal_for_viewer(peers_qs, request.user)[:100]

        matched_peers = []
        for u in peers_qs:
            p = getattr(u, "student_profile", None)
            reasons = []
            score = 0
            if p:
                if my_prog and (p.programme or "").strip().lower() == my_prog:
                    reasons.append("Same Programme")
                    score += 3
                if my_dept and (p.department or "").strip().lower() == my_dept:
                    reasons.append("Same Department")
                    score += 2
                if my_campus and (p.campus or "").strip().lower() == my_campus:
                    reasons.append("Same Campus")
                    score += 1
            if not reasons:
                reasons.append("Verified KU Peer")
            matched_peers.append(
                {
                    "id": u.id,
                    "username": u.username,
                    "display_name": u.get_full_name() or u.username,
                    "email_masked": mask_email(u.email),
                    "role": u.role,
                    "campus": p.campus if p else "",
                    "department": p.department if p else "",
                    "programme": p.programme if p else "",
                    "year_of_study": p.year_of_study if p else None,
                    "avatar_color": p.avatar_color if p else "#4b6bfb",
                    "match_reasons": reasons,
                    "_score": score,
                }
            )
        matched_peers.sort(key=lambda x: (-x["_score"], x["display_name"]))
        for item in matched_peers:
            item.pop("_score", None)

        my_group_ids = set(
            request.user.message_threads.filter(is_deleted=False).values_list("id", flat=True)
        )
        groups_qs = (
            MessageThread.objects.filter(
                thread_type__in=["GROUP", "CAMPUS_CHANNEL"],
                is_deleted=False,
                is_locked=False,
            )
            .exclude(id__in=my_group_ids)
            .select_related("course")
            .prefetch_related("participants")
            .order_by("-last_message_at", "-created_at")[:30]
        )
        matched_groups = []
        for g in groups_qs:
            g_score = 0
            if g.institution_type == my_inst:
                g_score += 2
            if g.course and my_dept and my_dept in (g.course.department.name or "").lower():
                g_score += 3
            matched_groups.append(
                {
                    "id": g.id,
                    "title": g.title or "Study Group",
                    "thread_type": g.thread_type,
                    "reason": g.reason or "",
                    "course_code": g.course.code if g.course else "",
                    "institution_type": g.institution_type,
                    "member_count": g.participants.count(),
                    "is_readonly_announcements": g.is_readonly_announcements,
                    "_score": g_score,
                }
            )
        matched_groups.sort(key=lambda x: (-x["_score"], -x["member_count"]))
        for item in matched_groups:
            item.pop("_score", None)

        return ok({"matched_peers": matched_peers[:15], "matched_groups": matched_groups[:15]})


class JoinGroupThreadView(APIView):
    """Join an open course/study group discovered via Study Discovery."""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        thread = generics.get_object_or_404(
            MessageThread,
            pk=pk,
            thread_type__in=["GROUP", "CAMPUS_CHANNEL"],
            is_deleted=False,
        )
        if thread.is_locked:
            return Response({"success": False, "message": "This group is currently locked."}, status=403)
        thread.participants.add(request.user)
        return ok({"thread_id": thread.id, "title": thread.title}, f"Joined {thread.title}")
