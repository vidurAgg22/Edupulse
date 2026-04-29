"""
core/decorators.py  –  Role-Based Access Control Decorators
These protect each view. If a user's role doesn't match, they get a 403.

Usage in views.py:
    @login_required
    @admin_required
    def my_admin_view(request): ...
"""

from functools import wraps
from django.shortcuts import redirect
from django.http import HttpResponseForbidden
from django.contrib.auth.decorators import login_required


def _role_required(allowed_roles):
    """
    Internal factory: returns a decorator that allows only the specified roles.
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            # Must be logged in (belt-and-suspenders – also use @login_required)
            if not request.user.is_authenticated:
                return redirect('login')
            # Check if the user has a Profile with the right role
            try:
                role = request.user.profile.role
            except Exception:
                return HttpResponseForbidden("No profile assigned to your account.")
            if role not in allowed_roles:
                return HttpResponseForbidden(
                    f"<h2>403 – Forbidden</h2>"
                    f"<p>Your role (<b>{role}</b>) is not allowed to access this page.</p>"
                    f"<a href='/dashboard/'>← Back to Dashboard</a>"
                )
            return view_func(request, *args, **kwargs)
        return _wrapped
    return decorator


# ── Public decorators used in views ──────────────────────────────────────────

def admin_required(view_func):
    """Only Admin role can access."""
    return login_required(_role_required(['admin'])(view_func))

def faculty_required(view_func):
    """Only Faculty role can access."""
    return login_required(_role_required(['faculty'])(view_func))

def hod_required(view_func):
    """Only HOD/Management role can access."""
    return login_required(_role_required(['hod'])(view_func))

def student_required(view_func):
    """Only Student role can access."""
    return login_required(_role_required(['student'])(view_func))

def admin_or_faculty_required(view_func):
    """Admin or Faculty can access."""
    return login_required(_role_required(['admin', 'faculty'])(view_func))

def staff_required(view_func):
    """Admin, Faculty, or HOD can access (not students)."""
    return login_required(_role_required(['admin', 'faculty', 'hod'])(view_func))
