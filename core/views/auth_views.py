"""
core/views/auth_views.py  –  Login, Logout, Dashboard Router
After login, each role is redirected to their own dashboard.
"""

from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages


def login_view(request):
    """
    Handles GET (show login form) and POST (process credentials).
    On success, redirects to /dashboard/ which routes by role.
    """
    if request.user.is_authenticated:
        return redirect('dashboard')  # Already logged in → go to dashboard

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, f"Welcome back, {user.first_name or user.username}!")
            return redirect('dashboard')
        else:
            messages.error(request, "Invalid username or password. Please try again.")

    return render(request, 'core/login.html')


def logout_view(request):
    """Logs out the user and redirects to landing page."""
    logout(request)
    messages.info(request, "You have been logged out successfully.")
    return redirect('home')


@login_required
def dashboard_router(request):
    """
    Central router: reads the user's role and redirects to the correct dashboard.
    This is the URL /dashboard/
    """
    try:
        role = request.user.profile.role
    except Exception:
        messages.error(request, "Your account has no role assigned. Contact admin.")
        logout(request)
        return redirect('login')

    role_url_map = {
        'admin':   'admin_dashboard',
        'faculty': 'faculty_dashboard',
        'hod':     'hod_dashboard',
        'student': 'student_dashboard',
    }
    target = role_url_map.get(role)
    if target:
        return redirect(target)
    return redirect('login')


def error_403(request, exception=None):
    """Custom 403 Forbidden page."""
    from django.shortcuts import render
    return render(request, '403.html', status=403)


def error_404(request, exception=None):
    """Custom 404 page."""
    return render(request, '404.html', status=404)


# ── LANDING PAGE ──────────────────────────────────────────────────────────────
def landing_page(request):
    """Public landing page at /. Logged-in users go to dashboard."""
    if request.user.is_authenticated:
        return redirect('dashboard')
    return render(request, 'core/landing.html')


# ── FORGOT PASSWORD ───────────────────────────────────────────────────────────
def forgot_password(request):
    """
    Step 1: User enters their username + email.
    Step 2: If match found, allow them to set a new password.
    """
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        email    = request.POST.get('email', '').strip()

        from django.contrib.auth.models import User
        try:
            user = User.objects.get(username=username, email__iexact=email)
            # Store user id in session — they'll set password on next step
            request.session['reset_user_id'] = user.id
            return redirect('reset_password')
        except User.DoesNotExist:
            messages.error(request, "No account found with that username and email.")

    return render(request, 'core/forgot_password.html')


def reset_password(request):
    """Step 2: Set a new password (only accessible after forgot_password verified)."""
    user_id = request.session.get('reset_user_id')
    if not user_id:
        messages.error(request, "Session expired. Please start again.")
        return redirect('forgot_password')

    from django.contrib.auth.models import User
    user = get_object_or_404(User, id=user_id)

    if request.method == 'POST':
        pw1 = request.POST.get('password1', '').strip()
        pw2 = request.POST.get('password2', '').strip()

        if len(pw1) < 8:
            messages.error(request, "Password must be at least 8 characters.")
        elif pw1 != pw2:
            messages.error(request, "Passwords do not match.")
        else:
            user.set_password(pw1)
            user.save()
            del request.session['reset_user_id']
            messages.success(request, "Password reset successful. Please log in.")
            return redirect('login')

    return render(request, 'core/reset_password.html', {'username': user.username})


# ─────────────────────────────────────────────────────────────────────────────
# FORGOT PASSWORD — custom simple version (no email required for demo)
# ─────────────────────────────────────────────────────────────────────────────
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.contrib.auth.models import User


def forgot_password(request):
    """Step 1: User enters their username/email to get a reset link."""
    if request.method == 'POST':
        identifier = request.POST.get('identifier', '').strip()
        # Find user by username OR email
        user = None
        try:
            user = User.objects.get(username=identifier)
        except User.DoesNotExist:
            try:
                user = User.objects.get(email=identifier)
            except User.DoesNotExist:
                pass

        if user:
            # Generate a secure token
            token = default_token_generator.make_token(user)
            uid   = urlsafe_base64_encode(force_bytes(user.pk))
            reset_url = request.build_absolute_uri(f'/reset-password/{uid}/{token}/')

            # Send email (prints to console in dev)
            from django.core.mail import send_mail
            from django.conf import settings as django_settings
            send_mail(
                subject='[EduPulse] Password Reset Request',
                message=(
                    f'Dear {user.get_full_name() or user.username},\n\n'
                    f'You requested a password reset for your EduPulse account.\n\n'
                    f'Click this link to reset your password:\n{reset_url}\n\n'
                    f'This link expires after one use.\n\n'
                    f'If you did not request this, ignore this email.\n\nEduPulse System'
                ),
                from_email=django_settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email] if user.email else [],
                fail_silently=True,
            )

        # Always show success (don't reveal if user exists - security)
        messages.success(request,
            'If that account exists, a password reset link has been sent. '
            'Check the terminal (console email) for the link in development mode.')
        return redirect('forgot_password')

    return render(request, 'core/forgot_password.html')


def reset_password(request, uidb64, token):
    """Step 2: User clicks the link and sets a new password."""
    try:
        uid  = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user is None or not default_token_generator.check_token(user, token):
        messages.error(request, 'This password reset link is invalid or has expired.')
        return redirect('forgot_password')

    if request.method == 'POST':
        pw1 = request.POST.get('password1', '')
        pw2 = request.POST.get('password2', '')
        if len(pw1) < 8:
            messages.error(request, 'Password must be at least 8 characters.')
        elif pw1 != pw2:
            messages.error(request, 'Passwords do not match.')
        else:
            user.set_password(pw1)
            user.save()
            messages.success(request, 'Password reset successfully! You can now log in.')
            return redirect('login')

    return render(request, 'core/reset_password.html', {'uidb64': uidb64, 'token': token})


