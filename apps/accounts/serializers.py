from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from . import presence
from .models import AuditLog, User

USERNAME_PATTERN = r"^[A-Za-z0-9._-]{3,30}$"


def _no_markup(value: str) -> str:
    if "<" in value or ">" in value:
        raise serializers.ValidationError("Names cannot contain < or >.")
    return value.strip()


class UserSerializer(serializers.ModelSerializer):
    display_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = ("username", "email", "first_name", "last_name", "display_name", "role",
                  "email_verified", "date_joined")
        read_only_fields = fields


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    username = serializers.RegexField(
        USERNAME_PATTERN, max_length=30,
        error_messages={"invalid": "Use 3 to 30 letters, numbers, dots, dashes or underscores."},
    )
    first_name = serializers.CharField(max_length=60, required=False, allow_blank=True,
                                       validators=[_no_markup])
    last_name = serializers.CharField(max_length=60, required=False, allow_blank=True,
                                      validators=[_no_markup])
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)
    password_confirm = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)
    registration_type = serializers.ChoiceField(
        choices=["STUDENT", "TEACHER", "LECTURER", "OTHERS"],
        required=False,
        default="STUDENT",
    )
    institution_type = serializers.ChoiceField(
        choices=["UNIVERSITY", "SECONDARY"],
        required=False,
        default="UNIVERSITY",
    )
    education_level = serializers.CharField(max_length=60, required=False, allow_blank=True, default="")
    university = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    department = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    programme = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    faculty = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    year_of_study = serializers.IntegerField(min_value=1, max_value=8, required=False, allow_null=True)
    campus = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    bio = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
    skipped_onboarding = serializers.BooleanField(required=False, default=False)

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("This username is taken.")
        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({"password_confirm": ["Passwords do not match."]})
        candidate = User(username=attrs["username"], email=attrs["email"],
                         first_name=attrs.get("first_name", ""), last_name=attrs.get("last_name", ""))
        try:
            validate_password(attrs["password"], user=candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)}) from exc
        return attrs


class LoginSerializer(serializers.Serializer):
    identifier = serializers.CharField(max_length=254)
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)


class EmailSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)

    def validate_email(self, value):
        return value.strip().lower()


class VerifyEmailSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=512)


class _NewPasswordMixin(serializers.Serializer):
    new_password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)
    new_password_confirm = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)

    def validate(self, attrs):
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError({"new_password_confirm": ["Passwords do not match."]})
        return attrs


class PasswordResetConfirmSerializer(_NewPasswordMixin):
    uid = serializers.CharField(max_length=64)
    token = serializers.CharField(max_length=256)


class PasswordChangeSerializer(_NewPasswordMixin):
    current_password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)


class UsernameChangeSerializer(serializers.Serializer):
    new_username = serializers.RegexField(
        USERNAME_PATTERN,
        max_length=30,
        error_messages={"invalid": "Use 3 to 30 letters, numbers, dots, dashes or underscores."},
    )

    def validate_new_username(self, value):
        value = value.strip()
        req = self.context.get("request")
        qs = User.objects.filter(username__iexact=value)
        if req and getattr(req, "user", None) and req.user.is_authenticated:
            qs = qs.exclude(pk=req.user.pk)
        if qs.exists():
            raise serializers.ValidationError("This username is already taken.")
        return value


class UserManageSerializer(serializers.ModelSerializer):
    display_name = serializers.CharField(read_only=True)
    registration_type = serializers.SerializerMethodField()
    institution_type = serializers.SerializerMethodField()
    university = serializers.SerializerMethodField()
    department = serializers.SerializerMethodField()
    campus = serializers.SerializerMethodField()
    programme = serializers.SerializerMethodField()
    faculty = serializers.SerializerMethodField()
    year_of_study = serializers.SerializerMethodField()
    semester = serializers.SerializerMethodField()
    bio = serializers.SerializerMethodField()
    avatar_url = serializers.SerializerMethodField()
    avatar_color = serializers.SerializerMethodField()
    friends_count = serializers.SerializerMethodField()
    groups = serializers.SerializerMethodField()
    availability_status = serializers.SerializerMethodField()
    is_online = serializers.SerializerMethodField()
    last_seen = serializers.SerializerMethodField()
    muted_until = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id", "username", "email", "first_name", "last_name", "display_name",
            "role", "is_active", "email_verified", "date_joined", "last_login",
            "registration_type", "institution_type", "university", "department", "campus",
            "programme", "faculty", "year_of_study", "semester", "bio",
            "avatar_url", "avatar_color", "friends_count", "groups",
            "availability_status", "is_online", "last_seen", "muted_until",
        )
        read_only_fields = (
            "id", "username", "email", "date_joined", "last_login", "display_name",
            "registration_type", "institution_type", "university", "department", "campus",
            "programme", "faculty", "year_of_study", "semester", "bio",
            "avatar_url", "avatar_color", "friends_count", "groups",
            "availability_status", "is_online", "last_seen", "muted_until",
        )

    def get_registration_type(self, obj) -> str:
        prof = getattr(obj, "student_profile", None)
        return prof.registration_type if prof else "STUDENT"

    def get_institution_type(self, obj) -> str:
        prof = getattr(obj, "student_profile", None)
        return prof.institution_type if prof else "UNIVERSITY"

    def get_muted_until(self, obj):
        prof = getattr(obj, "student_profile", None)
        return prof.muted_until if prof else None

    def get_university(self, obj) -> str:
        prof = getattr(obj, "student_profile", None)
        return prof.university if prof else ""

    def get_department(self, obj) -> str:
        prof = getattr(obj, "student_profile", None)
        return prof.department if prof else ""

    def get_campus(self, obj) -> str:
        prof = getattr(obj, "student_profile", None)
        return prof.campus if prof else ""

    def get_programme(self, obj) -> str:
        prof = getattr(obj, "student_profile", None)
        return prof.programme if prof else ""

    def get_faculty(self, obj) -> str:
        prof = getattr(obj, "student_profile", None)
        return prof.faculty if prof else ""

    def get_year_of_study(self, obj):
        prof = getattr(obj, "student_profile", None)
        return prof.year_of_study if prof else None

    def get_semester(self, obj):
        prof = getattr(obj, "student_profile", None)
        return prof.semester if prof else None

    def get_bio(self, obj) -> str:
        prof = getattr(obj, "student_profile", None)
        return prof.bio if prof else ""

    def get_avatar_url(self, obj) -> str:
        prof = getattr(obj, "student_profile", None)
        return prof.avatar.url if (prof and prof.avatar) else ""

    def get_avatar_color(self, obj) -> str:
        prof = getattr(obj, "student_profile", None)
        return prof.avatar_color if prof else "#4b6bfb"

    def get_friends_count(self, obj) -> int:
        from django.db.models import Q
        from .models import Friendship

        return Friendship.objects.filter(
            Q(requester=obj) | Q(addressee=obj),
            status="ACCEPTED",
        ).count()

    def get_groups(self, obj) -> list[dict]:
        return [
            {"id": t.id, "title": t.title or "Study Group", "thread_type": t.thread_type}
            for t in obj.message_threads.filter(thread_type__in=["GROUP", "CAMPUS_CHANNEL"], is_deleted=False)[:25]
        ]

    def get_availability_status(self, obj) -> str:
        prof = getattr(obj, "student_profile", None)
        return presence.get_presence_status(obj, profile=prof)

    def get_is_online(self, obj) -> bool:
        prof = getattr(obj, "student_profile", None)
        return presence.is_user_online(obj, profile=prof)

    def get_last_seen(self, obj):
        prof = getattr(obj, "student_profile", None)
        return prof.last_seen if prof else None

    def validate_role(self, value):
        if value not in User.Role.values:
            raise serializers.ValidationError(f"Invalid role. Choices are: {', '.join(User.Role.values)}.")
        return value


class AuditLogSerializer(serializers.ModelSerializer):
    actor_username = serializers.SerializerMethodField()
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = (
            "id", "action", "object_type", "object_id", "previous", "new",
            "reason", "ip_address", "created_at", "actor_username", "actor_name",
        )

    def get_actor_username(self, obj) -> str:
        return obj.actor.username if obj.actor else "system"

    def get_actor_name(self, obj) -> str:
        return obj.actor.display_name if obj.actor else "System"


class StudentProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    email = serializers.CharField(source="user.email", read_only=True)
    first_name = serializers.CharField(source="user.first_name", required=False, allow_blank=True)
    last_name = serializers.CharField(source="user.last_name", required=False, allow_blank=True)
    display_name = serializers.CharField(source="user.display_name", read_only=True)
    role = serializers.CharField(source="user.role", read_only=True)
    avatar_url = serializers.SerializerMethodField()
    chat_background_url = serializers.SerializerMethodField()
    availability_status = serializers.SerializerMethodField()
    is_online = serializers.SerializerMethodField()

    class Meta:
        from .models import StudentProfile
        model = StudentProfile
        fields = (
            "username",
            "email",
            "first_name",
            "last_name",
            "display_name",
            "role",
            "registration_type",
            "institution_type",
            "education_level",
            "university",
            "department",
            "onboarding_completed",
            "student_number",
            "programme",
            "faculty",
            "year_of_study",
            "semester",
            "campus",
            "phone",
            "bio",
            "avatar_color",
            "avatar_url",
            "chat_background_url",
            "availability_status",
            "is_online",
            "last_seen",
            "read_receipts_enabled",
            "typing_indicators_enabled",
            "preferences",
            "profile_visibility",
            "show_email",
            "show_phone",
            "allow_direct_messages",
            "preferred_language",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "username",
            "email",
            "display_name",
            "role",
            "avatar_url",
            "chat_background_url",
            "availability_status",
            "is_online",
            "last_seen",
            "created_at",
            "updated_at",
        )

    def get_avatar_url(self, obj) -> str:
        if obj.avatar:
            return obj.avatar.url
        return ""

    def get_chat_background_url(self, obj) -> str:
        if obj.chat_background:
            return obj.chat_background.url
        return ""

    def get_availability_status(self, obj) -> str:
        return presence.get_presence_status(obj.user, profile=obj)

    def get_is_online(self, obj) -> bool:
        return presence.is_user_online(obj.user, profile=obj)

    def update(self, instance, validated_data):
        user_data = validated_data.pop("user", {})
        if user_data:
            user = instance.user
            if "first_name" in user_data:
                user.first_name = user_data["first_name"]
            if "last_name" in user_data:
                user.last_name = user_data["last_name"]
            user.save(update_fields=["first_name", "last_name"])
        instance = super().update(instance, validated_data)
        if any(k in validated_data for k in ("university", "department", "programme", "faculty", "bio")) and (
            instance.university or instance.department or instance.programme or instance.faculty or instance.bio
        ):
            if not instance.onboarding_completed:
                instance.onboarding_completed = True
                instance.save(update_fields=["onboarding_completed", "updated_at"])
        return instance


class PrivacySettingsSerializer(serializers.ModelSerializer):
    class Meta:
        from .models import StudentProfile
        model = StudentProfile
        fields = (
            "profile_visibility",
            "show_email",
            "show_phone",
            "allow_direct_messages",
            "preferred_language",
        )


