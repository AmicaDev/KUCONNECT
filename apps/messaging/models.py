from django.conf import settings
from django.db import models


class MessageThread(models.Model):
    class Type(models.TextChoices):
        DIRECT = "DIRECT", "Direct Peer Message"
        GROUP = "GROUP", "Study Group Chat"
        CLASSMATES = "CLASSMATES", "Classmates Thread"
        CAMPUS_CHANNEL = "CAMPUS_CHANNEL", "Campus Channel"

    thread_type = models.CharField(max_length=20, choices=Type.choices, default=Type.DIRECT)
    title = models.CharField(max_length=150, blank=True)
    reason = models.CharField(max_length=200, blank=True)
    description = models.CharField(max_length=300, blank=True)
    avatar_color = models.CharField(max_length=20, default="#4b6bfb")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_message_threads",
    )
    participants = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="message_threads")
    course = models.ForeignKey(
        "quizzes.Course", null=True, blank=True, on_delete=models.SET_NULL, related_name="class_channels"
    )
    institution_type = models.CharField(
        max_length=20,
        choices=[("UNIVERSITY", "University"), ("SECONDARY", "Secondary School")],
        default="UNIVERSITY",
        db_index=True,
    )
    is_locked = models.BooleanField(default=False)
    is_readonly_announcements = models.BooleanField(default=False)
    is_deleted = models.BooleanField(default=False, db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="deleted_message_threads",
    )
    last_message_at = models.DateTimeField(auto_now_add=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-last_message_at"]

    def __str__(self):
        return f"Thread {self.id} ({self.thread_type})"


class ThreadUserState(models.Model):
    """Per-user thread state: mute, pin, archive, marked, soft-delete, and per-thread TTS prefs."""

    thread = models.ForeignKey(MessageThread, on_delete=models.CASCADE, related_name="user_states")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="thread_user_states"
    )
    is_muted = models.BooleanField(default=False)
    muted_until = models.DateTimeField(null=True, blank=True)
    is_pinned = models.BooleanField(default=False)
    is_archived = models.BooleanField(default=False)
    is_marked = models.BooleanField(default=False)
    is_favourite = models.BooleanField(default=False)
    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)
    tts_auto_read = models.BooleanField(null=True, blank=True)
    tts_speed = models.FloatField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("thread", "user")

    def __str__(self):
        return f"{self.user.username} state on thread {self.thread_id}"


class GroupInvite(models.Model):
    """Pending invitation allowing invited students to accept or decline joining a group chat."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACCEPTED = "ACCEPTED", "Accepted"
        DECLINED = "DECLINED", "Declined"

    thread = models.ForeignKey(MessageThread, on_delete=models.CASCADE, related_name="group_invites")
    inviter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sent_group_invites"
    )
    invitee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="received_group_invites"
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    responded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ("thread", "invitee")
        ordering = ["-created_at"]

    def __str__(self):
        return f"Invite {self.invitee.username} -> thread {self.thread_id} ({self.status})"


class DirectMessage(models.Model):
    class MessageType(models.TextChoices):
        TEXT = "TEXT", "Text"
        IMAGE = "IMAGE", "Image"
        AUDIO = "AUDIO", "Voice Note"
        VIDEO = "VIDEO", "Video"
        FILE = "FILE", "File"
        POLL = "POLL", "Poll"
        STUDY_INVITE = "STUDY_INVITE", "Study Session Invite"
        AUDIO_CALL = "AUDIO_CALL", "Voice / Audio Room"
        AI_CARD = "AI_CARD", "Shared AI Card"
        QUIZ_RESULT = "QUIZ_RESULT", "Shared Quiz Scorecard"

    thread = models.ForeignKey(MessageThread, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sent_direct_messages"
    )
    reply_to = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="replies"
    )
    deleted_for_everyone = models.BooleanField(default=False)
    deleted_for_users = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="hidden_direct_messages"
    )
    message_type = models.CharField(max_length=20, choices=MessageType.choices, default=MessageType.TEXT)
    body = models.TextField(max_length=4000, blank=True)
    attachment = models.FileField(upload_to="chat_attachments/%Y/%m/", null=True, blank=True)
    attachment_name = models.CharField(max_length=255, blank=True)
    attachment_mime = models.CharField(max_length=120, blank=True)
    attachment_size = models.PositiveIntegerField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    is_pinned = models.BooleanField(default=False, db_index=True)
    pinned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    is_ai_response = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["thread", "created_at"], name="msg_thread_created_idx"),
        ]

    def __str__(self):
        return f"{self.sender.username}: {self.body[:40]}"


class StarredMessage(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="starred_messages"
    )
    message = models.ForeignKey(
        DirectMessage, on_delete=models.CASCADE, related_name="starred_by"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "message")
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.username} starred msg {self.message_id}"


class ThreadReadState(models.Model):
    thread = models.ForeignKey(MessageThread, on_delete=models.CASCADE, related_name="read_states")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="thread_read_states"
    )
    last_read_message = models.ForeignKey(
        DirectMessage, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    last_read_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("thread", "user")

    def __str__(self):
        return f"{self.user.username} read thread {self.thread_id}"


class MessageReport(models.Model):
    """Reported peer message for Moderator Trust & Safety review."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending Review"
        RESOLVED = "RESOLVED", "Resolved"
        DISMISSED = "DISMISSED", "Dismissed"
        ESCALATED = "ESCALATED", "Escalated to Super Admin"

    message = models.ForeignKey(DirectMessage, on_delete=models.CASCADE, related_name="reports")
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="filed_message_reports"
    )
    reported_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="message_reports_received"
    )
    reason = models.CharField(max_length=80, default="INAPPROPRIATE")
    details = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    moderator_notes = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="reviewed_message_reports"
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"MsgReport #{self.id} [{self.status}]"


class FriendPost(models.Model):
    """Ephemeral 10-hour status posts & automated system/quiz headlines."""

    class PostType(models.TextChoices):
        USER_STATUS = "USER_STATUS", "Friend Status"
        SYSTEM_UPDATE = "SYSTEM_UPDATE", "System Update"
        SYSTEM_UPGRADE = "SYSTEM_UPGRADE", "System Upgrade"
        QUIZ_ALERT = "QUIZ_ALERT", "Quiz Alert"

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="friend_posts",
    )
    post_type = models.CharField(max_length=24, choices=PostType.choices, default=PostType.USER_STATUS, db_index=True)
    headline = models.CharField(max_length=160)
    caption = models.TextField(max_length=1000, blank=True)
    video = models.FileField(upload_to="friend_posts/videos/%Y/%m/", null=True, blank=True)
    video_duration_seconds = models.FloatField(default=0.0)
    expires_at = models.DateTimeField(db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"FriendPost #{self.id} ({self.post_type}): {self.headline[:40]}"


class FriendPostPhoto(models.Model):
    post = models.ForeignKey(FriendPost, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(upload_to="friend_posts/%Y/%m/")
    order = models.PositiveSmallIntegerField(default=1)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return f"Photo #{self.id} on FriendPost #{self.post_id}"


class FriendPostComment(models.Model):
    post = models.ForeignKey(FriendPost, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="friend_post_comments"
    )
    body = models.TextField(max_length=600, blank=True)
    emoji = models.CharField(max_length=16, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Comment by {self.author.username} on FriendPost #{self.post_id}"


class FriendPostVideoSlide(models.Model):
    """60-second status video slice (up to 3 slices / 180 seconds max)."""

    post = models.ForeignKey(FriendPost, on_delete=models.CASCADE, related_name="video_slides")
    order = models.PositiveSmallIntegerField(default=1)
    start_seconds = models.FloatField(default=0.0)
    end_seconds = models.FloatField(default=60.0)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return f"VideoSlide #{self.order} ({self.start_seconds}s-{self.end_seconds}s) on FriendPost #{self.post_id}"


class MessageReaction(models.Model):
    """Per-user emoji reaction toggle on a chat message."""

    message = models.ForeignKey(DirectMessage, on_delete=models.CASCADE, related_name="reactions")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="message_reactions"
    )
    emoji = models.CharField(max_length=16)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("message", "user", "emoji")
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.user.username} reacted {self.emoji} on msg {self.message_id}"


class ContactUnmaskGrant(models.Model):
    """Per-peer permission revealing a user's phone number strictly to one chat partner."""

    class Status(models.TextChoices):
        REQUESTED = "REQUESTED", "Requested"
        APPROVED = "APPROVED", "Approved"
        REVOKED = "REVOKED", "Revoked"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="contact_unmask_grants_given"
    )
    viewer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="contact_unmask_grants_received"
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.REQUESTED, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("owner", "viewer")

    def __str__(self):
        return f"{self.owner.username} -> {self.viewer.username} ({self.status})"
