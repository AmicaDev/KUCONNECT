import logging

from django.conf import settings
from django.contrib.auth import login, logout, update_session_auth_hash
from django.middleware.csrf import get_token
from django.db.models import Q
from django.utils import timezone
from rest_framework import generics, viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.responses import ok

from . import audit, permissions, presence, services
from .models import (
    AuditLog,
    User,
    exclude_internal_for_viewer,
    is_internal_privileged_user,
    mask_email,
    mask_phone,
)
from .permissions import IsAdminRole
from .serializers import (
    AuditLogSerializer,
    EmailSerializer,
    LoginSerializer,
    PasswordChangeSerializer,
    PasswordResetConfirmSerializer,
    RegisterSerializer,
    UserManageSerializer,
    UserSerializer,
    VerifyEmailSerializer,
)
from .throttling import AuthRateThrottle, PollRateThrottle

logger = logging.getLogger("ku.api")


def _no_store(response):
    response["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
    response["Pragma"] = "no-cache"
    return response


class _PublicAuthView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [AuthRateThrottle]


class CsrfView(APIView):
    """Sets the csrftoken cookie so the frontend can send X-CSRFToken."""

    permission_classes = [AllowAny]
    authentication_classes: list = []
    throttle_classes: list = []

    def get(self, request):
        get_token(request._request)
        return ok({"csrf": "cookie set"})


class SessionView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        from .models import StudentProfile
        from .serializers import StudentProfileSerializer

        user = request.user if request.user.is_authenticated else None
        profile_data = None
        if user is not None:
            prof, _ = StudentProfile.objects.get_or_create(user=user)
            profile_data = StudentProfileSerializer(prof, context={"request": request}).data
        return _no_store(ok({
            "authenticated": user is not None,
            "user": UserSerializer(user).data if user else None,
            "profile": profile_data,
            "guest": bool(user is None and request.session.get("guest_id")),
        }))


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return ok({"user": UserSerializer(request.user).data})


class RegisterView(_PublicAuthView):
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = services.register_user(
            email=data["email"],
            username=data["username"],
            password=data["password"],
            first_name=data.get("first_name", ""),
            last_name=data.get("last_name", ""),
            registration_type=data.get("registration_type", "STUDENT"),
            institution_type=data.get("institution_type", "UNIVERSITY"),
            education_level=data.get("education_level", ""),
            university=data.get("university", ""),
            department=data.get("department", ""),
            programme=data.get("programme", ""),
            faculty=data.get("faculty", ""),
            year_of_study=data.get("year_of_study"),
            campus=data.get("campus", ""),
            bio=data.get("bio", ""),
            skipped_onboarding=data.get("skipped_onboarding", False),
            request=request,
        )
        required = settings.EMAIL_VERIFICATION_REQUIRED
        message = "Account created. Check your email to verify it." if required else "Account created."
        payload = {"email": user.email, "verification_required": required}
        email_backend = getattr(settings, "EMAIL_BACKEND", "")
        if required and settings.DEBUG and (
            not getattr(settings, "EMAIL_HOST", "")
            or "console" in email_backend
            or "locmem" in email_backend
        ):
            from urllib.parse import quote
            from . import tokens
            payload["dev_verify_path"] = "/verify-email?token=" + quote(tokens.make_verification_token(user), safe="")
        return _no_store(ok(payload, message, status=201))


class LoginView(_PublicAuthView):
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = services.authenticate_user(
            identifier=serializer.validated_data["identifier"].strip(),
            password=serializer.validated_data["password"],
            request=request,
        )
        login(request._request, user)
        get_token(request._request)
        presence.mark_online(user, force_db=True)
        return _no_store(ok({"user": UserSerializer(user).data}, "Signed in"))


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        presence.mark_offline(request.user)
        logout(request._request)
        return ok(message="Signed out")


class PresenceHeartbeatView(APIView):
    """System-triggered heartbeat to keep a logged-in user marked ONLINE or OFFLINE on unload."""

    permission_classes = [IsAuthenticated]
    throttle_classes = [PollRateThrottle]

    def post(self, request):
        if bool(request.data.get("offline")) or request.query_params.get("offline") == "1":
            presence.mark_offline(request.user)
            return ok({"availability_status": "OFFLINE", "is_online": False})
        presence.mark_online(request.user, force_db=True)
        return ok({"availability_status": "ONLINE", "is_online": True})


class VerifyEmailView(_PublicAuthView):
    def post(self, request):
        serializer = VerifyEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = services.verify_email(serializer.validated_data["token"], request=request)
        login(request._request, user)
        get_token(request._request)
        presence.mark_online(user, force_db=True)
        return ok({"user": UserSerializer(user).data}, message="Email verified. You are now signed in.")


class GoogleConfigView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []

    def get(self, request):
        cid = getattr(settings, "GOOGLE_CLIENT_ID", "")
        return ok({"enabled": bool(cid), "client_id": cid})


class GoogleLoginView(_PublicAuthView):
    def post(self, request):
        import json
        import urllib.error
        import urllib.parse
        import urllib.request
        from .models import StudentProfile

        id_token = (request.data.get("credential") or request.data.get("id_token") or "").strip()
        if not id_token:
            return Response({"success": False, "message": "Google credential token is required."}, status=400)
        try:
            url = f"https://oauth2.googleapis.com/tokeninfo?id_token={urllib.parse.quote(id_token)}"
            with urllib.request.urlopen(url, timeout=10) as resp:
                info = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.HTTPError, urllib.error.URLError, ValueError):
            return Response({"success": False, "message": "Could not verify Google token."}, status=401)

        expected_cid = getattr(settings, "GOOGLE_CLIENT_ID", "")
        if expected_cid and info.get("aud") != expected_cid:
            return Response({"success": False, "message": "Google token audience mismatch."}, status=401)
        email = (info.get("email") or "").strip().lower()
        if not email or info.get("email_verified") not in (True, "true", "True"):
            return Response({"success": False, "message": "Verified Google email is required."}, status=400)

        user = User.objects.filter(email__iexact=email).first()
        if user is None:
            base_username = email.split("@")[0][:24] or "student"
            username = base_username
            counter = 1
            while User.objects.filter(username__iexact=username).exists():
                username = f"{base_username[:20]}{counter}"
                counter += 1
            user = User.objects.create_user(
                username=username,
                email=email,
                password=None,
                first_name=(info.get("given_name") or "")[:60],
                last_name=(info.get("family_name") or "")[:60],
                role=User.Role.STUDENT,
                email_verified=True,
            )
            StudentProfile.objects.get_or_create(user=user)
            audit.record("user.google_registered", actor=user, obj=user, request=request)
        elif not user.email_verified:
            user.email_verified = True
            user.save(update_fields=["email_verified", "updated_at"])

        if not user.is_active:
            return Response({"success": False, "message": "This account is deactivated."}, status=403)
        login(request._request, user)
        get_token(request._request)
        presence.mark_online(user, force_db=True)
        return ok({"user": UserSerializer(user).data}, "Signed in with Google")


class ResendVerificationView(_PublicAuthView):
    def post(self, request):
        serializer = EmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.request_verification_email(serializer.validated_data["email"])
        return ok(message="If that address needs verifying, we have sent a new link.")


class PasswordResetRequestView(_PublicAuthView):
    def post(self, request):
        serializer = EmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.request_password_reset(serializer.validated_data["email"])
        return ok(message="If an account exists for that email, we have sent reset instructions.")


class PasswordResetConfirmView(_PublicAuthView):
    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        services.confirm_password_reset(
            uid=data["uid"], token=data["token"], new_password=data["new_password"], request=request
        )
        return _no_store(ok(message="Password updated. You can now sign in."))


class PasswordChangeView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [AuthRateThrottle]

    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        services.change_password(
            user=request.user, current_password=data["current_password"],
            new_password=data["new_password"], request=request,
        )
        update_session_auth_hash(request._request, request.user)  # keep this session signed in
        return _no_store(ok(message="Password changed."))


class ChangeUsernameView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [AuthRateThrottle]

    def post(self, request):
        from .models import StudentProfile
        from .serializers import StudentProfileSerializer, UsernameChangeSerializer

        serializer = UsernameChangeSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        new_username = serializer.validated_data["new_username"]
        old_username = request.user.username
        request.user.username = new_username
        request.user.save(update_fields=["username", "updated_at"])
        audit.record(
            "user.username_changed",
            actor=request.user,
            obj=request.user,
            previous={"username": old_username},
            new={"username": new_username},
            request=request,
        )
        profile, _ = StudentProfile.objects.get_or_create(user=request.user)
        return ok(
            {
                "user": UserSerializer(request.user).data,
                "profile": StudentProfileSerializer(profile).data,
            },
            "Username updated successfully.",
        )


class GuestSessionView(_PublicAuthView):
    def post(self, request):
        return ok(services.start_guest_session(request))


class UserManagementViewSet(viewsets.ModelViewSet):
    """Admin management of user accounts, roles, suspension notifications, and deletion."""

    http_method_names = ["get", "patch", "delete", "head", "options"]
    serializer_class = UserManageSerializer
    queryset = User.objects.select_related("student_profile").all().order_by("-date_joined")

    def get_permissions(self):
        return [IsAdminRole()]

    def get_queryset(self):
        qs = User.objects.select_related("student_profile").all().order_by("-date_joined")
        params = self.request.query_params
        if params.get("role"):
            qs = qs.filter(role=params["role"])
        if params.get("is_active") in ("true", "1"):
            qs = qs.filter(is_active=True)
        elif params.get("is_active") in ("false", "0"):
            qs = qs.filter(is_active=False)
        q_term = params.get("q") or params.get("search")
        if q_term:
            term = q_term[:100]
            qs = qs.filter(
                Q(username__icontains=term) |
                Q(email__icontains=term) |
                Q(first_name__icontains=term) |
                Q(last_name__icontains=term) |
                Q(student_profile__university__icontains=term) |
                Q(student_profile__department__icontains=term) |
                Q(student_profile__programme__icontains=term)
            )
        return qs

    def perform_update(self, serializer):
        old_user = self.get_object()
        old_role = old_user.role
        old_active = old_user.is_active
        new_role = serializer.validated_data.get("role", old_role)
        if self.request.user.role != User.Role.SUPERADMIN and (
            old_role == User.Role.SUPERADMIN or new_role == User.Role.SUPERADMIN
        ):
            raise PermissionDenied("Only a Superadmin can modify Superadmin accounts or roles.")

        user = serializer.save()

        if "role" in serializer.validated_data:
            user.is_staff = user.role in (
                User.Role.SUPERADMIN,
                User.Role.DEVELOPER,
                User.Role.ADMIN,
                User.Role.STAFF,
                User.Role.KNOWLEDGE_ADMIN,
                User.Role.MODERATOR,
            )
            user.is_superuser = (user.role == User.Role.SUPERADMIN)
            user.save(update_fields=["is_staff", "is_superuser"])

        suspend_reason = (self.request.data.get("suspend_reason") or "").strip()
        resume_period = (self.request.data.get("resume_period") or "").strip()
        if old_active and not user.is_active:
            from apps.notifications.models import Notification

            reason_txt = suspend_reason or "Policy review by Kampala University Administration."
            resume_txt = f" Expected resume period: {resume_period}." if resume_period else ""
            Notification.objects.create(
                recipient=user,
                category=Notification.Category.SYSTEM,
                title="Account Suspended Notice",
                message=f"Your KU Connect account was suspended. Reason: {reason_txt}.{resume_txt}",
            )

        audit.record(
            "user.role_change" if old_role != user.role else ("user.suspended" if old_active and not user.is_active else "user.update"),
            actor=self.request.user,
            obj=user,
            previous={"role": old_role, "is_active": old_active},
            new={"role": user.role, "is_active": user.is_active, "suspend_reason": suspend_reason, "resume_period": resume_period},
            reason=suspend_reason or f"Updated by {self.request.user.username}",
            request=self.request,
        )

    def destroy(self, request, *args, **kwargs):
        target = self.get_object()
        if target.id == request.user.id:
            return Response({"success": False, "message": "You cannot delete your own admin account here."}, status=400)
        if target.role == User.Role.SUPERADMIN and request.user.role != User.Role.SUPERADMIN:
            raise PermissionDenied("Only a Superadmin can delete a Superadmin account.")
        uname = target.username
        audit.record("user.deleted_by_admin", actor=request.user, previous={"id": target.id, "username": uname, "role": target.role}, request=request)
        target.delete()
        return ok({"deleted_username": uname}, f"User @{uname} permanently deleted")


class AuditLogListView(generics.ListAPIView):
    """Audit trail of security-sensitive operations across the system."""

    permission_classes = [IsAdminRole]
    serializer_class = AuditLogSerializer

    def get_queryset(self):
        qs = AuditLog.objects.select_related("actor").order_by("-created_at")
        params = self.request.query_params
        if params.get("action"):
            qs = qs.filter(action=params["action"])
        if params.get("actor"):
            qs = qs.filter(actor__username=params["actor"])
        if params.get("q"):
            term = params["q"][:100]
            qs = qs.filter(Q(action__icontains=term) | Q(reason__icontains=term) | Q(object_id__icontains=term))
        return qs


class ProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from .models import StudentProfile
        from .serializers import StudentProfileSerializer

        profile, _ = StudentProfile.objects.get_or_create(user=request.user)
        return ok(StudentProfileSerializer(profile).data)

    def patch(self, request):
        from .models import StudentProfile
        from .serializers import StudentProfileSerializer

        profile, _ = StudentProfile.objects.get_or_create(user=request.user)
        serializer = StudentProfileSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return ok(serializer.data, "Profile updated successfully")


class PrivacySettingsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from .models import StudentProfile
        from .serializers import PrivacySettingsSerializer

        profile, _ = StudentProfile.objects.get_or_create(user=request.user)
        return ok(PrivacySettingsSerializer(profile).data)

    def patch(self, request):
        from .models import StudentProfile
        from .serializers import PrivacySettingsSerializer

        profile, _ = StudentProfile.objects.get_or_create(user=request.user)
        serializer = PrivacySettingsSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return ok(serializer.data, "Privacy settings saved")


class PublicUserProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, username):
        from .models import StudentProfile

        try:
            target_user = User.objects.get(username__iexact=username, is_active=True)
        except User.DoesNotExist:
            return Response({"success": False, "message": "User not found"}, status=404)

        viewer_is_internal = is_internal_privileged_user(request.user)
        if target_user != request.user and is_internal_privileged_user(target_user) and not viewer_is_internal:
            return Response({"success": False, "message": "User not found"}, status=404)

        profile, _ = StudentProfile.objects.get_or_create(user=target_user)

        masked_email = mask_email(target_user.email)
        masked_phone = mask_phone(profile.phone)

        data = {
            "username": target_user.username,
            "display_name": target_user.display_name,
            "role": target_user.role,
            "avatar_color": profile.avatar_color,
            "bio": profile.bio,
            "programme": profile.programme,
            "faculty": profile.faculty,
            "campus": profile.campus,
            "year_of_study": profile.year_of_study,
            "allow_direct_messages": profile.allow_direct_messages,
            "email_masked": masked_email,
            "contact_masked": masked_phone,
        }

        if request.user == target_user or viewer_is_internal:
            data["email"] = target_user.email
        elif profile.show_email:
            data["email"] = masked_email

        if (request.user == target_user or viewer_is_internal) and (profile.show_phone or viewer_is_internal or request.user == target_user):
            data["phone"] = profile.phone

        if profile.profile_visibility == "PRIVATE" and request.user != target_user and not viewer_is_internal:
            # Restrict visible fields for private profiles
            data = {
                "username": target_user.username,
                "display_name": target_user.display_name,
                "role": target_user.role,
                "avatar_color": profile.avatar_color,
                "allow_direct_messages": profile.allow_direct_messages,
                "is_private": True,
            }

        return ok(data)


class AvatarUploadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        from rest_framework.parsers import FormParser, MultiPartParser
        from .models import StudentProfile
        from .serializers import StudentProfileSerializer

        self.parser_classes = [MultiPartParser, FormParser]
        file_obj = request.FILES.get("avatar")
        if not file_obj:
            return Response({"success": False, "message": "No avatar file provided."}, status=400)
        if file_obj.size > 5 * 1024 * 1024:
            return Response({"success": False, "message": "Avatar must be 5 MB or smaller."}, status=400)
        profile, _ = StudentProfile.objects.get_or_create(user=request.user)
        profile.avatar = file_obj
        profile.save(update_fields=["avatar", "updated_at"])
        return ok(StudentProfileSerializer(profile).data, "Avatar updated")

    def get_parsers(self):
        from rest_framework.parsers import FormParser, MultiPartParser
        return [MultiPartParser(), FormParser()]


class ChatBackgroundUploadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        from rest_framework.parsers import FormParser, MultiPartParser
        from .models import StudentProfile
        from .serializers import StudentProfileSerializer

        self.parser_classes = [MultiPartParser, FormParser]
        file_obj = request.FILES.get("chat_background") or request.FILES.get("background")
        if not file_obj:
            return Response({"success": False, "message": "No background image file provided."}, status=400)
        if file_obj.size > 6 * 1024 * 1024:
            return Response({"success": False, "message": "Background image must be 6 MB or smaller."}, status=400)
        profile, _ = StudentProfile.objects.get_or_create(user=request.user)
        profile.chat_background = file_obj
        profile.save(update_fields=["chat_background", "updated_at"])
        return ok(StudentProfileSerializer(profile).data, "Chat background updated")

    def delete(self, request):
        from .models import StudentProfile
        from .serializers import StudentProfileSerializer

        profile, _ = StudentProfile.objects.get_or_create(user=request.user)
        if profile.chat_background:
            profile.chat_background.delete(save=False)
        profile.chat_background = None
        profile.save(update_fields=["chat_background", "updated_at"])
        return ok(StudentProfileSerializer(profile).data, "Chat background cleared")

    def get_parsers(self):
        from rest_framework.parsers import FormParser, MultiPartParser, JSONParser
        return [MultiPartParser(), FormParser(), JSONParser()]


class BlockedUsersView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from .models import BlockedUser

        blocks = BlockedUser.objects.filter(blocker=request.user).select_related("blocked", "blocked__student_profile")
        data = [
            {
                "id": b.blocked.id,
                "username": b.blocked.username,
                "display_name": b.blocked.display_name,
                "avatar_color": getattr(getattr(b.blocked, "student_profile", None), "avatar_color", "#12306b"),
                "blocked_at": b.created_at,
            }
            for b in blocks
        ]
        return ok(data)


class BlockUserView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        from .models import BlockedUser

        username = (request.data.get("username") or "").strip()
        if not username:
            return Response({"success": False, "message": "Username is required."}, status=400)
        try:
            target = User.objects.get(username__iexact=username, is_active=True)
        except User.DoesNotExist:
            return Response({"success": False, "message": "User not found."}, status=404)
        if is_internal_privileged_user(target) and not is_internal_privileged_user(request.user):
            return Response({"success": False, "message": "User not found."}, status=404)
        if target.id == request.user.id:
            return Response({"success": False, "message": "You cannot block yourself."}, status=400)
        BlockedUser.objects.get_or_create(blocker=request.user, blocked=target)
        return ok({"username": target.username}, f"Blocked {target.display_name}")


def _serialize_contact(c):
    u = c.contact_user
    prof = getattr(u, "student_profile", None)
    return {
        "id": c.id,
        "user_id": u.id,
        "username": u.username,
        "display_name": u.display_name,
        "role": u.role,
        "email_masked": mask_email(u.email),
        "nickname": c.nickname,
        "is_hidden": c.is_hidden,
        "programme": prof.programme if prof else "",
        "campus": prof.campus if prof else "",
        "avatar_color": prof.avatar_color if prof else "#4b6bfb",
        "avatar_url": prof.avatar.url if (prof and prof.avatar) else "",
        "availability_status": presence.get_presence_status(u, profile=prof),
        "is_online": presence.is_user_online(u, profile=prof),
        "last_seen": prof.last_seen if prof else None,
        "created_at": c.created_at,
    }


class ContactsListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from .models import UserContact

        contacts = UserContact.objects.filter(owner=request.user).select_related(
            "contact_user", "contact_user__student_profile"
        )
        contacts = exclude_internal_for_viewer(contacts, request.user, prefix="contact_user__")
        return ok([_serialize_contact(c) for c in contacts])


class SaveContactView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        from .models import UserContact

        username = (request.data.get("username") or "").strip()
        nickname = (request.data.get("nickname") or "").strip()[:120]
        if not username:
            return Response({"success": False, "message": "Username is required."}, status=400)
        try:
            target = User.objects.select_related("student_profile").get(username__iexact=username, is_active=True)
        except User.DoesNotExist:
            return Response({"success": False, "message": "User not found."}, status=404)
        if is_internal_privileged_user(target) and not is_internal_privileged_user(request.user):
            return Response({"success": False, "message": "User not found."}, status=404)
        if target.id == request.user.id:
            return Response({"success": False, "message": "You cannot save yourself as a contact."}, status=400)

        contact, created = UserContact.objects.get_or_create(
            owner=request.user,
            contact_user=target,
            defaults={"nickname": nickname, "is_hidden": False},
        )
        if not created:
            contact.is_hidden = False
            if nickname:
                contact.nickname = nickname
            contact.save(update_fields=["is_hidden", "nickname", "updated_at"])

        return ok(
            _serialize_contact(contact),
            f"Saved {target.display_name} to contacts",
            status=201 if created else 200,
        )


class HideContactView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        from .models import UserContact

        username = (request.data.get("username") or "").strip()
        is_hidden = bool(request.data.get("is_hidden", True))
        if not username:
            return Response({"success": False, "message": "Username is required."}, status=400)
        try:
            target = User.objects.select_related("student_profile").get(username__iexact=username, is_active=True)
        except User.DoesNotExist:
            return Response({"success": False, "message": "User not found."}, status=404)
        if is_internal_privileged_user(target) and not is_internal_privileged_user(request.user):
            return Response({"success": False, "message": "User not found."}, status=404)
        if target.id == request.user.id:
            return Response({"success": False, "message": "You cannot hide yourself."}, status=400)

        contact, _ = UserContact.objects.get_or_create(owner=request.user, contact_user=target)
        contact.is_hidden = is_hidden
        contact.save(update_fields=["is_hidden", "updated_at"])
        return ok(
            _serialize_contact(contact),
            "Contact hidden" if contact.is_hidden else "Contact unhidden",
        )


class RemoveContactView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        from .models import UserContact

        username = (request.data.get("username") or "").strip()
        if not username:
            return Response({"success": False, "message": "Username is required."}, status=400)
        UserContact.objects.filter(owner=request.user, contact_user__username__iexact=username).delete()
        return ok({"username": username}, "Contact removed")


class UnblockUserView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        from .models import BlockedUser

        username = (request.data.get("username") or "").strip()
        deleted, _ = BlockedUser.objects.filter(blocker=request.user, blocked__username__iexact=username).delete()
        if not deleted:
            return Response({"success": False, "message": "User was not blocked."}, status=404)
        return ok({"username": username}, "User unblocked")


class DeleteAccountView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        from django.contrib.auth import logout

        confirm = (request.data.get("confirm") or "").strip()
        password = request.data.get("password") or ""
        if confirm != "DELETE" and not (password and request.user.check_password(password)):
            return Response(
                {"success": False, "message": "Type DELETE or provide your current password to confirm account deletion."},
                status=400,
            )
        user = request.user
        audit.record(
            "account.deleted",
            actor=None,
            obj=user,
            previous={"username": user.username},
            request=request,
        )
        logout(request)
        user.delete()
        return ok(None, "Account permanently deleted")


def _serialize_directory_user(u, friend_ids=None):
    prof = getattr(u, "student_profile", None)
    return {
        "id": u.id,
        "username": u.username,
        "display_name": u.display_name,
        "email_masked": mask_email(u.email),
        "role": u.role,
        "registration_type": prof.registration_type if prof else "STUDENT",
        "institution_type": prof.institution_type if prof else "UNIVERSITY",
        "education_level": prof.education_level if prof else "",
        "university": prof.university if prof else "",
        "department": prof.department if prof else "",
        "programme": prof.programme if prof else "",
        "faculty": prof.faculty if prof else "",
        "year_of_study": prof.year_of_study if prof else None,
        "campus": prof.campus if prof else "",
        "bio": prof.bio if prof else "",
        "avatar_color": prof.avatar_color if prof else "#12306b",
        "avatar_url": prof.avatar.url if (prof and prof.avatar) else "",
        "availability_status": presence.get_presence_status(u, profile=prof),
        "is_online": presence.is_user_online(u, profile=prof),
        "last_seen": prof.last_seen if prof else None,
        "allow_direct_messages": prof.allow_direct_messages if prof else True,
        "is_friend": u.id in friend_ids if friend_ids is not None else False,
    }


def _friend_ids_for(user) -> set[int]:
    from .models import Friendship

    sent = Friendship.objects.filter(requester=user, status="ACCEPTED").values_list("addressee_id", flat=True)
    recv = Friendship.objects.filter(addressee=user, status="ACCEPTED").values_list("requester_id", flat=True)
    return set(sent) | set(recv)


class UserDirectoryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from django.db.models import Q
        from .models import BlockedUser, StudentProfile

        q = (request.query_params.get("q") or "").strip()
        filter_mode = (request.query_params.get("filter") or "all").strip().lower()
        inst_type = (request.query_params.get("institution_type") or "").strip().upper()
        campus = (request.query_params.get("campus") or "").strip()
        course = (request.query_params.get("course") or "").strip()
        department = (request.query_params.get("department") or "").strip()
        year = (request.query_params.get("year") or "").strip()
        blocked_ids = set(
            BlockedUser.objects.filter(blocker=request.user).values_list("blocked_id", flat=True)
        )
        blocked_by_ids = set(
            BlockedUser.objects.filter(blocked=request.user).values_list("blocker_id", flat=True)
        )
        excluded = blocked_ids | blocked_by_ids | {request.user.id}

        qs = (
            User.objects.filter(is_active=True)
            .exclude(id__in=excluded)
            .exclude(role__in=[User.Role.SUPERADMIN, User.Role.ADMIN, User.Role.DEVELOPER])
            .select_related("student_profile")
        )
        qs = exclude_internal_for_viewer(qs, request.user)
        if inst_type in ("UNIVERSITY", "SECONDARY"):
            qs = qs.filter(student_profile__institution_type=inst_type)
        if campus:
            qs = qs.filter(student_profile__campus__icontains=campus)
        if course:
            qs = qs.filter(student_profile__programme__icontains=course)
        if department:
            qs = qs.filter(student_profile__department__icontains=department)
        if year and year.isdigit():
            qs = qs.filter(student_profile__year_of_study=int(year))
        if q:
            qs = qs.filter(
                Q(username__icontains=q)
                | Q(first_name__icontains=q)
                | Q(last_name__icontains=q)
                | Q(student_profile__university__icontains=q)
                | Q(student_profile__campus__icontains=q)
                | Q(student_profile__department__icontains=q)
                | Q(student_profile__programme__icontains=q)
                | Q(student_profile__faculty__icontains=q)
            )
        my_profile = StudentProfile.objects.filter(user=request.user).first()
        if filter_mode == "classmates":
            qs = qs.filter(Q(role=User.Role.STUDENT) | Q(student_profile__registration_type="STUDENT"))
            if my_profile:
                if my_profile.university:
                    qs = qs.filter(student_profile__university__iexact=my_profile.university)
                if my_profile.campus:
                    qs = qs.filter(student_profile__campus__iexact=my_profile.campus)
                if my_profile.department:
                    qs = qs.filter(student_profile__department__iexact=my_profile.department)
                if my_profile.programme:
                    qs = qs.filter(student_profile__programme__iexact=my_profile.programme)
                if my_profile.year_of_study:
                    qs = qs.filter(student_profile__year_of_study=my_profile.year_of_study)

        friend_ids = _friend_ids_for(request.user)
        users = qs.order_by("first_name", "username")[:200]
        return ok([_serialize_directory_user(u, friend_ids) for u in users])


class FriendsListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        friend_ids = _friend_ids_for(request.user)
        users = (
            User.objects.filter(id__in=friend_ids, is_active=True)
            .select_related("student_profile")
            .order_by("first_name", "username")
        )
        users = exclude_internal_for_viewer(users, request.user)
        return ok([_serialize_directory_user(u, friend_ids) for u in users])


class AddFriendView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        from .models import BlockedUser, Friendship

        username = (request.data.get("username") or "").strip()
        if not username:
            return Response({"success": False, "message": "Username is required."}, status=400)
        try:
            target = User.objects.select_related("student_profile").get(username__iexact=username, is_active=True)
        except User.DoesNotExist:
            return Response({"success": False, "message": "User not found."}, status=404)
        if is_internal_privileged_user(target) and not is_internal_privileged_user(request.user):
            return Response({"success": False, "message": "User not found."}, status=404)
        if target.id == request.user.id:
            return Response({"success": False, "message": "You cannot add yourself as a friend."}, status=400)
        if BlockedUser.objects.filter(
            Q(blocker=request.user, blocked=target) | Q(blocker=target, blocked=request.user)
        ).exists():
            return Response({"success": False, "message": "Messaging is blocked between these accounts."}, status=403)

        existing = Friendship.objects.filter(
            Q(requester=request.user, addressee=target) | Q(requester=target, addressee=request.user)
        ).first()
        if existing:
            if existing.status != "ACCEPTED":
                existing.status = "ACCEPTED"
                existing.save(update_fields=["status"])
        else:
            Friendship.objects.create(requester=request.user, addressee=target, status="ACCEPTED")
        return ok(_serialize_directory_user(target, {target.id}), f"Added {target.display_name} to Friends", status=201)


class RemoveFriendView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        from .models import Friendship

        username = (request.data.get("username") or "").strip()
        Friendship.objects.filter(
            Q(requester=request.user, addressee__username__iexact=username)
            | Q(addressee=request.user, requester__username__iexact=username)
        ).delete()
        return ok({"username": username}, "Friend removed")


class PeopleYouMayKnowView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from .models import BlockedUser, StudentProfile

        blocked_ids = set(
            BlockedUser.objects.filter(blocker=request.user).values_list("blocked_id", flat=True)
        )
        blocked_by_ids = set(
            BlockedUser.objects.filter(blocked=request.user).values_list("blocker_id", flat=True)
        )
        excluded = blocked_ids | blocked_by_ids | {request.user.id}
        qs = (
            User.objects.filter(is_active=True)
            .exclude(id__in=excluded)
            .filter(
                Q(role__in=[User.Role.STUDENT, User.Role.LECTURER, User.Role.TEACHER])
                | Q(student_profile__registration_type__in=["STUDENT", "LECTURER", "TEACHER"])
            )
            .filter(
                Q(student_profile__university__icontains="Kampala University")
                | Q(student_profile__campus__in=["Ggaba", "Luwero", "Jinja", "Masaka", "Mutundwe", "Kampala University"])
                | Q(email__iendswith="@ku.ac.ug")
            )
            .select_related("student_profile")
        )
        qs = exclude_internal_for_viewer(qs, request.user)
        q = (request.query_params.get("q") or "").strip()
        if q:
            qs = qs.filter(
                Q(username__icontains=q)
                | Q(first_name__icontains=q)
                | Q(last_name__icontains=q)
                | Q(student_profile__campus__icontains=q)
                | Q(student_profile__university__icontains=q)
                | Q(student_profile__department__icontains=q)
            )
        my_profile = StudentProfile.objects.filter(user=request.user).first()
        friend_ids = _friend_ids_for(request.user)

        def _rank(u):
            prof = getattr(u, "student_profile", None)
            same_campus = int(bool(my_profile and my_profile.campus and prof and prof.campus.lower() == my_profile.campus.lower()))
            same_dept = int(bool(my_profile and my_profile.department and prof and prof.department.lower() == my_profile.department.lower()))
            return (-same_campus, -same_dept, u.first_name.lower(), u.username.lower())

        ranked = sorted(qs[:100], key=_rank)[:50]
        return ok([_serialize_directory_user(u, friend_ids) for u in ranked])


class AdminCreateUserView(APIView):
    permission_classes = [IsAdminRole]

    def post(self, request):
        from .models import StudentProfile

        username = (request.data.get("username") or "").strip()
        email = (request.data.get("email") or "").strip().lower()
        password = request.data.get("password") or ""
        first_name = (request.data.get("first_name") or "").strip()[:60]
        last_name = (request.data.get("last_name") or "").strip()[:60]
        role = (request.data.get("role") or User.Role.STUDENT).strip().upper()
        institution_type = (request.data.get("institution_type") or "UNIVERSITY").strip().upper()
        university = (request.data.get("university") or "Kampala University").strip()[:150]
        department = (request.data.get("department") or "").strip()[:150]

        if not username or not email or len(password) < 8:
            return Response({"success": False, "message": "Username, email, and password (8+ chars) are required."}, status=400)
        if role not in User.Role.values:
            return Response({"success": False, "message": "Invalid role."}, status=400)
        if role == User.Role.SUPERADMIN and request.user.role != User.Role.SUPERADMIN:
            return Response({"success": False, "message": "Only Super Admin can create Super Admin accounts."}, status=403)
        if User.objects.filter(username__iexact=username).exists() or User.objects.filter(email__iexact=email).exists():
            return Response({"success": False, "message": "Username or email already exists."}, status=400)

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name,
            role=role,
            email_verified=True,
        )
        user.is_staff = role in (User.Role.SUPERADMIN, User.Role.ADMIN, User.Role.STAFF, User.Role.KNOWLEDGE_ADMIN, User.Role.MODERATOR)
        user.is_superuser = role == User.Role.SUPERADMIN
        user.save(update_fields=["is_staff", "is_superuser"])
        StudentProfile.objects.create(
            user=user,
            registration_type="LECTURER" if role == User.Role.LECTURER else ("TEACHER" if role == User.Role.TEACHER else "STUDENT"),
            institution_type=institution_type if institution_type in ("UNIVERSITY", "SECONDARY") else "UNIVERSITY",
            university=university,
            department=department,
            onboarding_completed=True,
        )
        audit.record("admin.user_created", actor=request.user, obj=user, new={"username": username, "role": role}, request=request)
        return ok(UserManageSerializer(user).data, "User account created", status=201)


class ModeratorAuditLogView(generics.ListAPIView):
    permission_classes = [permissions.IsModeratorRole]
    serializer_class = AuditLogSerializer

    def get_queryset(self):
        return AuditLog.objects.select_related("actor").order_by("-created_at")[:100]


class ModeratorMuteUserView(APIView):
    permission_classes = [permissions.IsModeratorRole]

    def post(self, request, pk):
        from datetime import timedelta
        from .models import StudentProfile

        target = generics.get_object_or_404(User, pk=pk)
        if target.role in (User.Role.SUPERADMIN, User.Role.ADMIN):
            return Response({"success": False, "message": "Moderators cannot mute or suspend Admin accounts."}, status=403)
        action_name = (request.data.get("action") or "mute").strip().lower()
        hours = int(request.data.get("hours") or 24)
        reason = (request.data.get("reason") or "").strip()[:200]
        prof, _ = StudentProfile.objects.get_or_create(user=target)
        if action_name == "mute":
            prof.muted_until = timezone.now() + timedelta(hours=max(1, min(720, hours)))
            prof.save(update_fields=["muted_until", "updated_at"])
        elif action_name == "unmute":
            prof.muted_until = None
            prof.save(update_fields=["muted_until", "updated_at"])
        elif action_name == "suspend":
            target.is_active = False
            target.save(update_fields=["is_active"])
        elif action_name == "activate":
            target.is_active = True
            target.save(update_fields=["is_active"])
        else:
            return Response({"success": False, "message": "Invalid action (use mute, unmute, suspend, activate)."}, status=400)
        audit.record(
            f"moderator.user_{action_name}",
            actor=request.user,
            obj=target,
            new={"action": action_name, "hours": hours},
            reason=reason,
            request=request,
        )
        return ok(UserManageSerializer(target).data, f"Action '{action_name}' applied to @{target.username}")


