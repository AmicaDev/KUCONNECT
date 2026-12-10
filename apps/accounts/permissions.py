from rest_framework.permissions import BasePermission

from . import roles


class HasRole(BasePermission):
    """Allow active, authenticated users whose role is in `allowed_roles`."""

    allowed_roles: frozenset = frozenset()
    message = "You do not have permission to perform this action."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and getattr(user, "role", None) in self.allowed_roles
        )


def role_required(*allowed: str) -> type[HasRole]:
    return type("RoleRequired", (HasRole,), {"allowed_roles": frozenset(allowed)})


class IsSuperAdmin(HasRole):
    allowed_roles = frozenset({roles.SUPERADMIN})


class IsDeveloper(HasRole):
    allowed_roles = roles.DEVELOPER_ROLES


class IsAdminRole(HasRole):
    allowed_roles = roles.ADMIN_ROLES


class IsKnowledgeManager(HasRole):
    allowed_roles = roles.KNOWLEDGE_ROLES


class IsAcademicReviewer(HasRole):
    allowed_roles = roles.ACADEMIC_REVIEW_ROLES


class IsModeratorRole(HasRole):
    allowed_roles = roles.MODERATION_ROLES


class IsStaffRole(HasRole):
    allowed_roles = roles.STAFF_ROLES


class IsTeachingStaff(HasRole):
    allowed_roles = roles.TEACHING_STAFF_ROLES


class IsStudentRole(HasRole):
    allowed_roles = frozenset({roles.STUDENT})


class GuestOrAuthenticated(BasePermission):
    """Signed-in users, or visitors holding a guest session (see services.start_guest_session)."""

    message = "Start a guest session or sign in to continue."

    def has_permission(self, request, view):
        user = request.user
        if user and user.is_authenticated and user.is_active:
            return True
        session = getattr(request, "session", None)
        return bool(session and session.get("guest_id"))
