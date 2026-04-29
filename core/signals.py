"""
core/signals.py  –  Django Signals
post_save on Result triggers:
  1. Email alert to student + faculty if marks < threshold
  2. In-app Notification for the student
  3. AuditLog entry
"""
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.conf import settings
from django.core.mail import send_mail
from .models import Result, AuditLog, Notification


def log_action(user, action, detail, request=None):
    """Helper to create an audit log entry."""
    ip = None
    if request:
        x_forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
        ip = x_forwarded.split(',')[0] if x_forwarded else request.META.get('REMOTE_ADDR')
    AuditLog.objects.create(user=user, action=action, detail=detail[:500], ip_address=ip)


@receiver(post_save, sender=Result)
def check_performance_alert(sender, instance, created, **kwargs):
    """Fires on new Result — sends email + creates in-app notification if below threshold."""
    if not created:
        return

    threshold = getattr(settings, 'PERFORMANCE_ALERT_THRESHOLD', 40)
    pct       = instance.percentage
    student   = instance.student
    subject   = instance.subject

    if pct < threshold:
        # ── Email the student ─────────────────────────────────────────────
        if student.email:
            send_mail(
                subject=f"[EduPulse] Performance Alert – {subject.name}",
                message=(
                    f"Dear {student.get_full_name() or student.username},\n\n"
                    f"Your marks in {subject.name}: {instance.marks_obtained}/{instance.max_marks} "
                    f"({pct}%) are below the minimum threshold of {threshold}%.\n\n"
                    f"Please consult your faculty for guidance.\n\nEduPulse System"
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[student.email],
                fail_silently=True,
            )

        # ── Email the faculty ─────────────────────────────────────────────
        faculty = subject.faculty
        if faculty and faculty.email:
            send_mail(
                subject=f"[EduPulse] Student Alert – {student.username} in {subject.name}",
                message=(
                    f"Dear {faculty.get_full_name() or faculty.username},\n\n"
                    f"Student {student.username} scored {pct}% in {subject.name}, "
                    f"below the alert threshold of {threshold}%.\n\nEduPulse System"
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[faculty.email],
                fail_silently=True,
            )

        # ── In-app notification for student ───────────────────────────────
        Notification.objects.create(
            user    = student,
            message = (f"⚠ Low marks alert: You scored {pct}% in {subject.name} "
                       f"({instance.marks_obtained}/{instance.max_marks}). "
                       f"Please speak to your faculty."),
            link    = '/student/',
        )
