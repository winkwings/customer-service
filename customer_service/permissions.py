"""
Server-side access rules for the customer service module.

TODO-PORTAL: replace user_role() and require_manage with the Portal's
PortalIdentity + central access decorator/mixin once the company shares them.
Until then, roles are read from Django groups named after the Portal roles.

Role matrix (from the company, 2026-11-08):
  Owner, Admin, Sales -> create, edit, change status, resolve, delete, view.
  Employee            -> no access (not stated; default deny - see OPEN_QUESTIONS.md).
"""
from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied

MANAGE_ROLES = frozenset({"Owner", "Admin", "Sales"})


def user_role(user):
    """Return the user's Portal role name, or None. TODO-PORTAL: use PortalIdentity."""
    if not user.is_authenticated or not user.is_active:
        return None
    names = set(user.groups.values_list("name", flat=True))
    for role in ("Owner", "Admin", "Sales", "Employee"):
        if role in names:
            return role
    return None


def can_manage(user):
    return user_role(user) in MANAGE_ROLES


def require_manage(view):
    """Module-level check on every view: signed in, active, and in an allowed role."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not can_manage(request.user):
            raise PermissionDenied("You don't have access to customer service files.")
        return view(request, *args, **kwargs)

    return wrapper
