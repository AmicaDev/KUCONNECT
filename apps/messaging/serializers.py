from rest_framework import serializers

from apps.accounts import presence
from apps.accounts.models import is_internal_privileged_user, mask_email, mask_phone

from .models import (
    ContactUnmaskGrant,
    DirectMessage,
    FriendPost,
    FriendPostComment,
    FriendPostPhoto,
    FriendPostVideoSlide,
    GroupInvite,
    MessageThread,
    StarredMessage,
)


class DirectMessageSerializer(serializers.ModelSerializer):
    sender_username = serializers.CharField(source="sender.username", read_only=True)
    sender_name = serializers.CharField(source="sender.display_name", read_only=True)
    sender_avatar_color = serializers.SerializerMethodField()
    sender_avatar_url = serializers.SerializerMethodField()
    attachment_url = serializers.SerializerMethodField()
    is_starred = serializers.SerializerMethodField()
    is_read = serializers.SerializerMethodField()
    is_delivered = serializers.SerializerMethodField()
    reactions = serializers.SerializerMethodField()
    reply_to_preview = serializers.SerializerMethodField()

    class Meta:
        model = DirectMessage
        fields = [
            "id",
            "thread",
            "sender",
            "sender_username",
            "sender_name",
            "sender_avatar_color",
            "sender_avatar_url",
            "message_type",
            "body",
            "attachment_url",
            "attachment_name",
            "attachment_mime",
            "attachment_size",
            "metadata",
            "is_pinned",
            "reactions",
            "reply_to_preview",
            "deleted_for_everyone",
            "is_ai_response",
            "is_starred",
            "is_delivered",
            "is_read",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "thread",
            "sender",
            "sender_username",
            "sender_name",
            "sender_avatar_color",
            "sender_avatar_url",
            "attachment_url",
            "is_pinned",
            "reactions",
            "reply_to_preview",
            "deleted_for_everyone",
            "is_starred",
            "is_delivered",
            "is_read",
            "created_at",
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if getattr(instance, "deleted_for_everyone", False):
            data["body"] = "This message was deleted"
            data["attachment_url"] = ""
            data["attachment_name"] = ""
            data["attachment_mime"] = ""
            data["metadata"] = {}
        return data

    def get_reply_to_preview(self, obj):
        rt = getattr(obj, "reply_to", None)
        if not rt:
            return None
        return {
            "id": rt.id,
            "sender_username": rt.sender.username if rt.sender else "",
            "sender_name": rt.sender.display_name if rt.sender else "",
            "message_type": rt.message_type,
            "body": "This message was deleted" if rt.deleted_for_everyone else (rt.body or rt.attachment_name or rt.message_type),
        }

    def get_sender_avatar_color(self, obj) -> str:
        prof = getattr(obj.sender, "student_profile", None)
        return prof.avatar_color if prof else "#4b6bfb"

    def get_sender_avatar_url(self, obj) -> str:
        prof = getattr(obj.sender, "student_profile", None)
        if prof and prof.avatar:
            return prof.avatar.url
        return ""

    def get_attachment_url(self, obj) -> str:
        if obj.attachment:
            return obj.attachment.url
        return ""

    def get_is_starred(self, obj) -> bool:
        req_user = self.context.get("request_user")
        if not req_user:
            return False
        starred_ids = self.context.get("starred_ids")
        if starred_ids is not None:
            return obj.id in starred_ids
        return StarredMessage.objects.filter(user=req_user, message=obj).exists()

    def get_is_read(self, obj) -> bool:
        req_user = self.context.get("request_user")
        if not req_user or obj.sender_id != req_user.id:
            return False
        other_reads = self.context.get("other_read_max_id")
        if other_reads is not None:
            return obj.id <= other_reads
        return False

    def get_is_delivered(self, obj) -> bool:
        if self.get_is_read(obj):
            return True
        return bool(self.context.get("other_online", False))

    def get_reactions(self, obj) -> list[dict]:
        req_user = self.context.get("request_user")
        req_uid = req_user.id if req_user else None
        grouped = {}
        for r in obj.reactions.all():
            entry = grouped.setdefault(r.emoji, {"emoji": r.emoji, "count": 0, "reacted_by_me": False})
            entry["count"] += 1
            if req_uid and r.user_id == req_uid:
                entry["reacted_by_me"] = True
        return list(grouped.values())


class MessageThreadListSerializer(serializers.ModelSerializer):
    last_message = serializers.SerializerMethodField()
    pinned_message = serializers.SerializerMethodField()
    recipient = serializers.SerializerMethodField()
    participants_list = serializers.SerializerMethodField()
    unread_count = serializers.SerializerMethodField()
    message_count = serializers.SerializerMethodField()
    is_muted = serializers.SerializerMethodField()
    muted_until = serializers.SerializerMethodField()
    is_pinned = serializers.SerializerMethodField()
    is_archived = serializers.SerializerMethodField()
    is_marked = serializers.SerializerMethodField()
    is_favourite = serializers.SerializerMethodField()
    pending_invites = serializers.SerializerMethodField()
    tts_auto_read = serializers.SerializerMethodField()
    tts_speed = serializers.SerializerMethodField()

    class Meta:
        model = MessageThread
        fields = [
            "id",
            "thread_type",
            "title",
            "reason",
            "description",
            "avatar_color",
            "created_by",
            "course",
            "institution_type",
            "is_locked",
            "is_readonly_announcements",
            "last_message_at",
            "last_message",
            "pinned_message",
            "recipient",
            "participants_list",
            "unread_count",
            "message_count",
            "is_muted",
            "muted_until",
            "is_pinned",
            "is_archived",
            "is_marked",
            "is_favourite",
            "pending_invites",
            "tts_auto_read",
            "tts_speed",
        ]

    def _user_state(self, obj):
        req_user = self.context.get("request_user")
        if not req_user:
            return None
        for st in obj.user_states.all():
            if st.user_id == req_user.id:
                return st
        return None

    def get_is_muted(self, obj) -> bool:
        from django.utils import timezone

        st = self._user_state(obj)
        if not st:
            return False
        if st.muted_until and st.muted_until > timezone.now():
            return True
        return bool(st.is_muted)

    def get_muted_until(self, obj):
        from django.utils import timezone

        st = self._user_state(obj)
        if st and st.muted_until and st.muted_until > timezone.now():
            return st.muted_until.isoformat()
        return None

    def get_is_pinned(self, obj) -> bool:
        st = self._user_state(obj)
        return st.is_pinned if st else False

    def get_is_archived(self, obj) -> bool:
        st = self._user_state(obj)
        return st.is_archived if st else False

    def get_is_marked(self, obj) -> bool:
        st = self._user_state(obj)
        return st.is_marked if st else False

    def get_is_favourite(self, obj) -> bool:
        st = self._user_state(obj)
        return st.is_favourite if st else False

    def get_message_count(self, obj) -> int:
        return obj.messages.count()

    def get_pending_invites(self, obj):
        if obj.thread_type != MessageThread.Type.GROUP:
            return []
        return [
            {
                "id": inv.id,
                "username": inv.invitee.username,
                "display_name": inv.invitee.display_name,
                "created_at": inv.created_at,
            }
            for inv in obj.group_invites.all()
            if inv.status == GroupInvite.Status.PENDING
        ]

    def get_tts_auto_read(self, obj):
        st = self._user_state(obj)
        return st.tts_auto_read if st else None

    def get_tts_speed(self, obj):
        st = self._user_state(obj)
        return st.tts_speed if st else None

    def get_last_message(self, obj):
        msg = obj.messages.order_by("-created_at").first()
        if not msg:
            return None
        preview = msg.body[:80] if msg.body else (f"[{msg.message_type.title()}] {msg.attachment_name}" if msg.attachment_name else f"[{msg.message_type}]")
        return {
            "id": msg.id,
            "sender_name": msg.sender.display_name,
            "message_type": msg.message_type,
            "body": preview,
            "created_at": msg.created_at,
        }

    def get_participants_list(self, obj):
        req_user = self.context.get("request_user")
        viewer_is_internal = is_internal_privileged_user(req_user) if req_user else False
        items = []
        is_group = obj.thread_type in (MessageThread.Type.GROUP, MessageThread.Type.CAMPUS_CHANNEL)
        for p in obj.participants.all():
            if req_user and not viewer_is_internal and p.id != req_user.id and is_internal_privileged_user(p):
                continue
            prof = getattr(p, "student_profile", None)
            entry = {
                "id": p.id,
                "username": p.username,
                "display_name": p.display_name,
                "email_masked": mask_email(p.email),
                "role": p.role,
                "programme": prof.programme if prof else "",
                "institution_type": prof.institution_type if prof else "UNIVERSITY",
                "avatar_color": prof.avatar_color if prof else "#4b6bfb",
                "avatar_url": prof.avatar.url if (prof and prof.avatar) else "",
                "availability_status": presence.get_presence_status(p, profile=prof),
                "is_online": presence.is_user_online(p, profile=prof),
                "last_seen": prof.last_seen if prof else None,
            }
            if is_group:
                # Never expose raw student contact numbers in group chats.
                entry["contact_masked"] = mask_phone(prof.phone if prof else "")
            items.append(entry)
        return items

    def get_recipient(self, obj):
        req_user = self.context.get("request_user")
        if not req_user:
            return None
        if obj.thread_type in (MessageThread.Type.GROUP, MessageThread.Type.CAMPUS_CHANNEL):
            return {
                "id": None,
                "username": obj.title or "Study Group",
                "display_name": obj.title or "Study Group",
                "role": obj.thread_type,
                "avatar_color": obj.avatar_color or "#4b6bfb",
                "avatar_url": "",
                "availability_status": "ONLINE",
            }
        other = obj.participants.exclude(id=req_user.id).first()
        if not other:
            return {
                "username": req_user.username,
                "display_name": "Saved Notes (You)",
                "avatar_color": "#4b6bfb",
                "avatar_url": "",
                "availability_status": "ONLINE",
            }
        prof = getattr(other, "student_profile", None)
        raw_phone = prof.phone if prof else ""
        viewer_grant = ContactUnmaskGrant.objects.filter(owner=other, viewer=req_user).first()
        owner_grant = ContactUnmaskGrant.objects.filter(owner=req_user, viewer=other).first()
        unmask_status = viewer_grant.status if viewer_grant else "NONE"
        peer_unmask_request = owner_grant.status if owner_grant else "NONE"
        return {
            "id": other.id,
            "username": other.username,
            "display_name": other.display_name,
            "email_masked": mask_email(other.email),
            "role": other.role,
            "university": prof.university if prof else "",
            "campus": prof.campus if prof else "",
            "department": prof.department if prof else "",
            "programme": prof.programme if prof else "",
            "faculty": prof.faculty if prof else "",
            "year_of_study": prof.year_of_study if prof else None,
            "bio": prof.bio if prof else "",
            "contact_masked": mask_phone(raw_phone),
            "unmasked_phone": raw_phone if unmask_status == ContactUnmaskGrant.Status.APPROVED else "",
            "unmask_status": unmask_status,
            "peer_unmask_request": peer_unmask_request,
            "avatar_color": prof.avatar_color if prof else "#4b6bfb",
            "avatar_url": prof.avatar.url if (prof and prof.avatar) else "",
            "availability_status": presence.get_presence_status(other, profile=prof),
            "is_online": presence.is_user_online(other, profile=prof),
            "last_seen": prof.last_seen if prof else None,
        }

    def get_pinned_message(self, obj):
        pinned = obj.messages.filter(is_pinned=True, deleted_for_everyone=False).select_related("sender").order_by("-id").first()
        if not pinned:
            return None
        return {
            "id": pinned.id,
            "body": pinned.body or pinned.attachment_name or pinned.message_type,
            "sender_name": pinned.sender.display_name if pinned.sender else "",
        }

    def get_unread_count(self, obj) -> int:
        req_user = self.context.get("request_user")
        if not req_user:
            return 0
        read_state = None
        for rs in obj.read_states.all():
            if rs.user_id == req_user.id:
                read_state = rs
                break
        if not read_state or not read_state.last_read_message_id:
            return obj.messages.exclude(sender=req_user).count()
        return obj.messages.exclude(sender=req_user).filter(id__gt=read_state.last_read_message_id).count()


class SendMessageSerializer(serializers.Serializer):
    body = serializers.CharField(max_length=4000, required=False, allow_blank=True, default="")
    message_type = serializers.ChoiceField(choices=DirectMessage.MessageType.choices, required=False, default=DirectMessage.MessageType.TEXT)
    metadata = serializers.JSONField(required=False, default=dict)
    is_ai_response = serializers.BooleanField(required=False, default=False)
    reply_to_id = serializers.IntegerField(required=False, allow_null=True)


class StartThreadSerializer(serializers.Serializer):
    recipient_username = serializers.CharField(max_length=150)
    message = serializers.CharField(max_length=4000, required=False, allow_blank=True, default="")
    thread_type = serializers.ChoiceField(
        choices=[MessageThread.Type.DIRECT, MessageThread.Type.CLASSMATES],
        required=False,
        default=MessageThread.Type.DIRECT,
    )


class GroupInviteSerializer(serializers.ModelSerializer):
    thread_id = serializers.IntegerField(source="thread.id", read_only=True)
    thread_title = serializers.CharField(source="thread.title", read_only=True)
    thread_reason = serializers.CharField(source="thread.reason", read_only=True)
    thread_description = serializers.CharField(source="thread.description", read_only=True)
    thread_avatar_color = serializers.CharField(source="thread.avatar_color", read_only=True)
    member_count = serializers.SerializerMethodField()
    inviter_username = serializers.CharField(source="inviter.username", read_only=True)
    inviter_name = serializers.CharField(source="inviter.display_name", read_only=True)

    class Meta:
        model = GroupInvite
        fields = [
            "id",
            "thread_id",
            "thread_title",
            "thread_reason",
            "thread_description",
            "thread_avatar_color",
            "member_count",
            "inviter_username",
            "inviter_name",
            "status",
            "created_at",
        ]

    def get_member_count(self, obj) -> int:
        return obj.thread.participants.count()


class FriendPostPhotoSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = FriendPostPhoto
        fields = ["id", "order", "url"]

    def get_url(self, obj) -> str:
        return obj.image.url if obj.image else ""


class FriendPostVideoSlideSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = FriendPostVideoSlide
        fields = ["id", "order", "start_seconds", "end_seconds", "url"]

    def get_url(self, obj) -> str:
        return obj.post.video.url if obj.post and obj.post.video else ""


class FriendPostCommentSerializer(serializers.ModelSerializer):
    author_username = serializers.CharField(source="author.username", read_only=True)
    author_name = serializers.CharField(source="author.display_name", read_only=True)
    author_email_masked = serializers.SerializerMethodField()

    class Meta:
        model = FriendPostComment
        fields = ["id", "author_username", "author_name", "author_email_masked", "body", "emoji", "created_at"]

    def get_author_email_masked(self, obj) -> str:
        return mask_email(obj.author.email) if obj.author else ""


class FriendPostSerializer(serializers.ModelSerializer):
    author_username = serializers.SerializerMethodField()
    author_name = serializers.SerializerMethodField()
    author_role = serializers.SerializerMethodField()
    author_email_masked = serializers.SerializerMethodField()
    author_avatar_url = serializers.SerializerMethodField()
    author_avatar_color = serializers.SerializerMethodField()
    photos = FriendPostPhotoSerializer(many=True, read_only=True)
    video_url = serializers.SerializerMethodField()
    video_slides = FriendPostVideoSlideSerializer(many=True, read_only=True)
    comments = serializers.SerializerMethodField()
    comment_count = serializers.SerializerMethodField()
    minutes_remaining = serializers.SerializerMethodField()

    class Meta:
        model = FriendPost
        fields = [
            "id",
            "post_type",
            "headline",
            "caption",
            "author_username",
            "author_name",
            "author_role",
            "author_email_masked",
            "author_avatar_url",
            "author_avatar_color",
            "photos",
            "video_url",
            "video_duration_seconds",
            "video_slides",
            "comments",
            "comment_count",
            "created_at",
            "expires_at",
            "minutes_remaining",
        ]

    def _hide_internal_author(self, obj) -> bool:
        return bool(
            obj.post_type != FriendPost.PostType.USER_STATUS
            and (not obj.author or is_internal_privileged_user(obj.author))
        )

    def get_video_url(self, obj) -> str:
        return obj.video.url if obj.video else ""

    def get_author_username(self, obj) -> str:
        if self._hide_internal_author(obj):
            return "kuenquiry.system"
        return obj.author.username if obj.author else "kuenquiry.system"

    def get_author_name(self, obj) -> str:
        if self._hide_internal_author(obj):
            return "KuEnquiry System"
        return obj.author.display_name if obj.author else "KuEnquiry System"

    def get_author_role(self, obj) -> str:
        if self._hide_internal_author(obj):
            return "SYSTEM"
        return obj.author.role if obj.author else "SYSTEM"

    def get_author_email_masked(self, obj) -> str:
        if self._hide_internal_author(obj) or not obj.author:
            return ""
        return mask_email(obj.author.email)

    def _visible_comments_qs(self, obj):
        req_user = self.context.get("request_user")
        comments = list(obj.comments.all())
        if req_user and not is_internal_privileged_user(req_user):
            comments = [c for c in comments if not is_internal_privileged_user(c.author)]
        return comments

    def get_comments(self, obj):
        return FriendPostCommentSerializer(self._visible_comments_qs(obj), many=True).data

    def get_author_avatar_url(self, obj) -> str:
        if self._hide_internal_author(obj):
            return ""
        prof = getattr(obj.author, "student_profile", None) if obj.author else None
        return prof.avatar.url if (prof and prof.avatar) else ""

    def get_author_avatar_color(self, obj) -> str:
        if obj.post_type != FriendPost.PostType.USER_STATUS:
            return "#10b981"
        prof = getattr(obj.author, "student_profile", None) if obj.author else None
        return prof.avatar_color if prof else "#4b6bfb"

    def get_comment_count(self, obj) -> int:
        return len(self._visible_comments_qs(obj))

    def get_minutes_remaining(self, obj) -> int:
        from django.utils import timezone

        delta = obj.expires_at - timezone.now()
        return max(0, int(delta.total_seconds() // 60))
