import hashlib
import logging
import uuid

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.cache import cache
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from rest_framework.exceptions import APIException, ValidationError

from apps.core.net import client_ip

from . import audit, emails, lockout, tokens
from .models import StudentProfile, User

security_log = logging.getLogger("ku.security")

RESEND_COOLDOWN_SECONDS = 60


class InvalidCredentials(APIException):
    status_code = 401
    default_detail = "Invalid email, username or password."
    default_code = "invalid_credentials"
    public_message = default_detail


class EmailNotVerified(APIException):
    status_code = 403
    default_detail = "Verify your email address before signing in."
    default_code = "email_not_verified"
    public_message = default_detail


class AccountLocked(APIException):
    status_code = 429
    default_detail = "Too many failed sign-in attempts. Please wait and try again."
    default_code = "account_locked"
    public_message = default_detail


def _django_request(request):
    return getattr(request, "_request", request)


def _password_errors(password: str, user=None) -> None:
    try:
        validate_password(password, user=user)
    except DjangoValidationError as exc:
        raise ValidationError({"new_password": list(exc.messages)}) from exc


def _cooldown(prefix: str, email: str) -> bool:
    """True when a message was sent recently to this address (skip sending)."""
    key = f"{prefix}:{hashlib.sha256(email.lower().encode()).hexdigest()}"
    return not cache.add(key, 1, RESEND_COOLDOWN_SECONDS)


_REG_TYPE_TO_ROLE = {
    "STUDENT": User.Role.STUDENT,
    "TEACHER": User.Role.TEACHER,
    "LECTURER": User.Role.LECTURER,
    "OTHERS": User.Role.OTHER,
}


# ------------------------------------------------------------------ registration
def register_user(
    *,
    email,
    username,
    password,
    first_name="",
    last_name="",
    registration_type="STUDENT",
    education_level="",
    institution_type="UNIVERSITY",
    university="",
    department="",
    programme="",
    faculty="",
    year_of_study=None,
    campus="",
    bio="",
    skipped_onboarding=False,
    request=None,
) -> User:
    reg_type = (registration_type or "STUDENT").upper()
    role = _REG_TYPE_TO_ROLE.get(reg_type, User.Role.STUDENT)
    uni = (university or "").strip()[:150]
    dept = (department or "").strip()[:150]
    prog = (programme or dept).strip()[:120]
    fac = (faculty or "").strip()[:120]
    onboarded = (not skipped_onboarding) and bool(uni and (dept or prog or fac))
    try:
        with transaction.atomic():
            user = User.objects.create_user(
                username=username, email=email, password=password,
                first_name=first_name, last_name=last_name, role=role,
            )
            StudentProfile.objects.create(
                user=user,
                registration_type=reg_type if reg_type in _REG_TYPE_TO_ROLE else "STUDENT",
                institution_type=(institution_type or "UNIVERSITY").upper()
                if (institution_type or "").upper() in ("UNIVERSITY", "SECONDARY")
                else "UNIVERSITY",
                education_level=(education_level or "").strip()[:60],
                university=uni,
                department=dept,
                programme=prog,
                faculty=fac,
                year_of_study=year_of_study,
                campus=(campus or "").strip()[:120],
                bio=(bio or "").strip()[:500],
                onboarding_completed=onboarded,
            )
            audit.record("user.registered", actor=user, obj=user, request=request)
    except IntegrityError as exc:  # race with a concurrent registration
        raise ValidationError({"email": ["An account with these details already exists."]}) from exc
    if settings.EMAIL_VERIFICATION_REQUIRED:
        emails.send_verification_email(user)
    return user


def verify_email(token: str, request=None) -> User:
    invalid = ValidationError({"token": ["This verification link is invalid or has expired."]})
    data = tokens.read_verification_token(token)
    if not data:
        raise invalid
    user = User.objects.filter(pk=data.get("uid"), email=data.get("email"), is_active=True).first()
    if user is None:
        raise invalid
    if not user.email_verified:
        user.email_verified = True
        user.save(update_fields=["email_verified", "updated_at"])
        audit.record("user.email_verified", actor=user, obj=user, request=request)
    return user


def request_verification_email(email: str) -> None:
    """Always silent about whether the address exists."""
    if _cooldown("verify-resend", email):
        return
    user = User.objects.filter(email__iexact=email, is_active=True, email_verified=False).first()
    if user:
        emails.send_verification_email(user)


# ------------------------------------------------------------------ sign-in
def authenticate_user(*, identifier: str, password: str, request) -> User:
    ip = client_ip(request)
    if lockout.is_locked(identifier, ip):
        security_log.warning("Sign-in blocked by lockout ip=%s", ip)
        raise AccountLocked()

    lookup = {"email__iexact": identifier} if "@" in identifier else {"username__iexact": identifier}
    candidate = User.objects.filter(**lookup).first()
    user = None
    if candidate is not None:
        user = authenticate(request=_django_request(request), username=candidate.username,
                            password=password)
    else:
        User().set_password(password)  # equalise timing so unknown accounts are not detectable

    if user is None:
        lockout.register_failure(identifier, ip)
        security_log.warning("Failed sign-in ip=%s", ip)
        raise InvalidCredentials()

    if settings.EMAIL_VERIFICATION_REQUIRED and not user.email_verified:
        raise EmailNotVerified()

    lockout.clear(identifier, ip)
    security_log.info("Sign-in user_id=%s ip=%s", user.pk, ip)
    return user


# ------------------------------------------------------------------ passwords
def request_password_reset(email: str) -> None:
    """Always silent about whether the address exists."""
    if _cooldown("reset-request", email):
        return
    user = User.objects.filter(email__iexact=email, is_active=True).first()
    if user:
        emails.send_password_reset_email(user)


def confirm_password_reset(*, uid: str, token: str, new_password: str, request=None) -> User:
    invalid = ValidationError({"token": ["This reset link is invalid or has expired."]})
    pk = tokens.decode_uid(uid)
    user = User.objects.filter(pk=pk, is_active=True).first() if pk else None
    if user is None or not default_token_generator.check_token(user, token):
        raise invalid
    _password_errors(new_password, user)
    user.set_password(new_password)
    user.save(update_fields=["password", "updated_at"])
    audit.record("user.password_reset", actor=user, obj=user, request=request)
    return user


def change_password(*, user: User, current_password: str, new_password: str, request=None) -> None:
    if not user.check_password(current_password):
        raise ValidationError({"current_password": ["Current password is incorrect."]})
    _password_errors(new_password, user)
    user.set_password(new_password)
    user.save(update_fields=["password", "updated_at"])
    audit.record("user.password_changed", actor=user, obj=user, request=request)


# ------------------------------------------------------------------ guests
def start_guest_session(request) -> dict:
    """Anonymous visitors get a session-bound guest id. No account or history is created."""
    user = request.user
    if user.is_authenticated:
        return {"role": user.role, "guest_id": None}
    session = request.session
    if not session.get("guest_id"):
        session["guest_id"] = uuid.uuid4().hex
    return {"role": User.Role.GUEST, "guest_id": session["guest_id"]}
