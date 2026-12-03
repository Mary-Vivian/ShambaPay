from rest_framework.permissions import BasePermission

from .models import User

OWNER = User.Role.OWNER
CLERK = User.Role.CLERK
ACCOUNTANT = User.Role.ACCOUNTANT
STAFF = (OWNER, CLERK, ACCOUNTANT)


class RolePermission(BasePermission):
    """Reads `role_map` on the view: {action_name: (roles...)} with an optional
    "*" fallback. Returning False for an authenticated user gives a 403."""

    message = "Your role is not allowed to do this."

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.organization_id and user.is_active):
            return False
        role_map = getattr(view, "role_map", {})
        action = getattr(view, "action", None) or request.method.lower()
        roles = role_map.get(action, role_map.get("*", ()))
        return user.role in roles


def roles(*allowed):
    """Permission class for function-style or single-purpose views."""

    class _Roles(BasePermission):
        message = "Your role is not allowed to do this."

        def has_permission(self, request, view):
            user = request.user
            return bool(user and user.is_authenticated and user.organization_id and user.is_active and user.role in allowed)

    return _Roles
