"""
core/views/shared_views.py
  - my_profile (all roles)
  - result_slip (students)
  - notification views (mark read, list)
  - audit log helper function used across views
"""
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.contrib.auth import update_session_auth_hash
from core.models import Result, Notification, AuditLog
from core.decorators import student_required, admin_required


# ── Audit log helper (import and call this from any view) ─────────────────────
def log_action(user, action, detail, request=None):
    """Call this from any view to record an audit entry."""
    ip = None
    if request:
        x_fwd = request.META.get('HTTP_X_FORWARDED_FOR')
        ip = x_fwd.split(',')[0].strip() if x_fwd else request.META.get('REMOTE_ADDR')
    try:
        AuditLog.objects.create(user=user, action=action, detail=detail, ip_address=ip)
    except Exception:
        pass


# ── Profile ───────────────────────────────────────────────────────────────────
@login_required
def my_profile(request):
    user    = request.user
    profile = user.profile

    if request.method == 'POST':
        user.first_name    = request.POST.get('first_name', '').strip()
        user.last_name     = request.POST.get('last_name',  '').strip()
        user.email         = request.POST.get('email', '').strip()
        profile.phone      = request.POST.get('phone', '').strip()
        profile.department = request.POST.get('department', '').strip()
        user.save()
        profile.save()

        old_pw  = request.POST.get('old_password', '')
        new_pw  = request.POST.get('new_password', '').strip()
        new_pw2 = request.POST.get('new_password2', '').strip()

        if old_pw or new_pw or new_pw2:
            if not user.check_password(old_pw):
                messages.error(request, "Current password is incorrect.")
            elif new_pw != new_pw2:
                messages.error(request, "New passwords do not match.")
            elif len(new_pw) < 8:
                messages.error(request, "New password must be at least 8 characters.")
            else:
                user.set_password(new_pw)
                user.save()
                update_session_auth_hash(request, user)
                log_action(user, 'edit', "Changed password via profile page", request)
                messages.success(request, "Password changed successfully.")
                return redirect('my_profile')

        messages.success(request, "Profile updated successfully.")
        return redirect('my_profile')

    return render(request, 'core/profile.html', {'profile': profile})


# ── Result Slip ───────────────────────────────────────────────────────────────
@student_required
def result_slip(request):
    student = request.user
    results = (
        Result.objects.filter(student=student)
              .select_related('subject', 'subject__batch')
              .order_by('subject__semester', 'subject__code')
    )
    semester_filter = request.GET.get('semester', '')
    if semester_filter:
        results = results.filter(subject__semester=semester_filter)

    semesters = {}
    for r in results:
        semesters.setdefault(r.subject.semester, []).append(r)

    from django.db.models import Avg
    total     = results.count()
    passed    = results.filter(grade__in=['O','A+','A','B+','B','C']).count()
    avg_marks = results.aggregate(avg=Avg('marks_obtained'))['avg']

    return render(request, 'student/result_slip.html', {
        'student':         student,
        'semesters':       semesters,
        'total':           total,
        'passed':          passed,
        'failed':          total - passed,
        'avg_marks':       round(avg_marks or 0, 2),
        'semester_filter': semester_filter,
        'sem_range':       range(1, 9),
    })


# ── Notifications ─────────────────────────────────────────────────────────────
@login_required
def notifications_list(request):
    notifs = Notification.objects.filter(recipient=request.user)
    # Mark all as read when list is viewed
    notifs.filter(is_read=False).update(is_read=True)
    return render(request, 'core/notifications.html', {'notifications': notifs})


@login_required
def mark_notification_read(request, notif_id):
    notif = get_object_or_404(Notification, id=notif_id, recipient=request.user)
    notif.is_read = True
    notif.save()
    return JsonResponse({'status': 'ok'})


@login_required
def unread_count(request):
    count = Notification.objects.filter(recipient=request.user, is_read=False).count()
    return JsonResponse({'count': count})


# ── Audit Log page (admin only) ───────────────────────────────────────────────
@admin_required
def audit_log_view(request):
    from django.core.paginator import Paginator
    logs = AuditLog.objects.select_related('user').all()
    action_filter = request.GET.get('action', '')
    if action_filter:
        logs = logs.filter(action=action_filter)
    paginator = Paginator(logs, 30)
    page      = paginator.get_page(request.GET.get('page', 1))
    return render(request, 'admin_panel/audit_log.html', {
        'logs':          page,
        'action_filter': action_filter,
        'actions':       AuditLog.ACTION_CHOICES,
    })


# ─────────────────────────────────────────────────────────────────────────────
# NOTIFICATIONS — API and mark-read
# ─────────────────────────────────────────────────────────────────────────────
from core.models import Notification
from django.http import JsonResponse


@login_required
def api_notifications(request):
    """Returns unread notifications for the logged-in user as JSON."""
    notifs = Notification.objects.filter(
        user=request.user, is_read=False
    ).order_by('-created_at')[:10]
    data = [{
        'id':      n.id,
        'message': n.message,
        'link':    n.link,
        'time':    n.created_at.strftime('%d %b, %H:%M'),
    } for n in notifs]
    return JsonResponse({'notifications': data, 'count': len(data)})


@login_required
def mark_notifications_read(request):
    """Marks all notifications as read for current user."""
    if request.method == 'POST':
        Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    return JsonResponse({'status': 'ok'})


@login_required
def check_default_pw(request):
    """Returns whether admin is still using the default password."""
    is_default = request.user.check_password('admin123')
    return JsonResponse({'is_default': is_default})
