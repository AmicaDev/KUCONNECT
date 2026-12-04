from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.accounts import roles


class KnowledgeManagePermission(BasePermission):
    """Staff roles may read management data; only knowledge managers may change it."""

    message = "You do not have permission to manage knowledge."

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.is_active):
            return False
        allowed = roles.STAFF_ROLES if request.method in SAFE_METHODS else roles.KNOWLEDGE_ROLES
        return user.role in allowed
